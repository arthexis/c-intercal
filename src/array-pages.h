/* Experimental page backing for closed INTERCAL programs.
 * GPL-2.0-or-later. Included by cesspool.c after whole-buffer helpers.
 * A descriptor's dims identifies its private page table. A page table
 * owns one ref per page. The public descriptor ABI is unchanged. */
#include <stdint.h>
#define ICK_PAGE_BYTES 4096U
struct ick_page { size_t refs; union { unsigned char bytes[ICK_PAGE_BYTES]; ick_type16 tail[ICK_PAGE_BYTES/sizeof(ick_type16)]; ick_type32 hybrid[ICK_PAGE_BYTES/sizeof(ick_type32)]; } data; };
struct ick_page_table {
  struct ick_page_table *next;
  size_t *dims;
  size_t count,bytes;
  struct ick_page *pages[];
};
static int array_pages;
static struct ick_page_table *page_tables[256];
void ick_array_pages_enable(void) { if (array_cow==2) array_pages=1; }
void ick_array_auto_enable(void) { if (array_cow==2) array_pages=2; }
/* Bounded non-owning locality hints. Exact bitmap up to 64 pages. */
struct locality_hint {
  const ick_array *owner;
  size_t bytes;
  uint64_t dirty;
  unsigned score,tracking,cooldown,nested_seen;
};
static struct locality_hint locality[256];
static struct locality_hint *locality_slot(const ick_array *a)
{
  return locality+(((size_t)a/sizeof(void*))%256U);
}
static void locality_reset(const ick_array *a)
{
  struct locality_hint *h=locality_slot(a);
  if (h->owner==a) memset(h,0,sizeof *h);
}
static struct locality_hint *locality_get(unsigned type,const ick_array *a)
{
  struct locality_hint *h;
  size_t width=type==ick_TAIL?sizeof(ick_type16):sizeof(ick_type32),bytes;
  if (array_pages!=2 || a->rank!=1 || !a->dims ||
      a->dims[0]>64U*ICK_PAGE_BYTES/width) return NULL;
  bytes=a->dims[0]*width;
  if (bytes<32768U) return NULL;
  h=locality_slot(a);
  if (h->owner!=a || h->bytes!=bytes) {
    memset(h,0,sizeof *h); h->owner=a; h->bytes=bytes;
  }
  return h;
}
static void locality_sample(struct locality_hint *h)
{
  unsigned dirty=0;
  uint64_t mask;
  if (!h || !h->tracking) return;
  mask=h->dirty;
  /* Count only until density is known to exceed the sparse limit. */
  while (mask && dirty<=((h->bytes-1)/ICK_PAGE_BYTES+1)/4) {
    mask &= mask-1; ++dirty;
  }
  if (dirty && dirty<=((h->bytes-1)/ICK_PAGE_BYTES+1)/4) {
    if (h->score<8) ++h->score;
  } else {
    unsigned penalty=dirty?3:1;
    h->score=h->score>penalty?h->score-penalty:0;
    if (dirty && h->score<2) {
      h->cooldown=7; h->nested_seen=0;
    }
  }
  h->tracking=0; h->dirty=0;
}
static int locality_stash(unsigned type,unsigned index,const ick_array *a)
{
  struct locality_hint *h;
  if (array_pages==1) return 1;
  h=locality_get(type,a);
  if (!h) return 0;
  locality_sample(h);
  if (h->cooldown) { --h->cooldown; return 0; }
  h->tracking=1;
  if (!a->data.tail && h->score>=2) return 1;
  if (h->score>=3 && array_nested(type,index)) {
    h->nested_seen=1; return 1;
  }
  /* A learned nested pattern can promote the next outermost snapshot.
   * This avoids conversion of a fresh contiguous root every round. */
  return h->score>=6 && h->nested_seen;
}
/* Only STASH starts a sample. The hot write path never allocates or
 * initializes history; resize invalidates it and RETRIEVE ends it. */
static void locality_mark(const ick_array *a,unsigned page)
{
  struct locality_hint *h=locality_slot(a);
  if (h->owner==a && h->tracking && page<64U)
    h->dirty |= UINT64_C(1)<<page;
}
static void locality_write(unsigned type,const ick_array *a,size_t index)
{
  locality_mark(a,(unsigned)(index*(type==ick_TAIL?sizeof(ick_type16):
                                            sizeof(ick_type32))/ICK_PAGE_BYTES));
}
static void locality_bulk(unsigned type,const ick_array *a)
{
  struct locality_hint *h=locality_get(type,a);
  if (h) { h->dirty=UINT64_MAX; h->tracking=1; }
}
static void locality_restore(unsigned type,const ick_array *a)
{
  locality_sample(locality_get(type,a));
}

static struct ick_page_table **page_find(const ick_array *a)
{
  struct ick_page_table **p=page_tables+(((size_t)a->dims/sizeof(size_t))%256U);
  while (*p && (*p)->dims!=a->dims) p=&(*p)->next;
  return p;
}
static struct ick_page *page_new(void)
{
  struct ick_page *p=malloc(sizeof *p);
  if (p) p->refs=1;
  return p;
}
static struct ick_page_table *page_table_new(size_t *dims,size_t bytes)
{
  size_t count=(bytes-1)/ICK_PAGE_BYTES+1;
  struct ick_page_table *t;
  if (count>(SIZE_MAX-sizeof *t)/sizeof(struct ick_page *)) return NULL;
  t=malloc(sizeof *t+count*sizeof *t->pages);
  if (!t) return NULL;
  t->dims=dims; t->count=count; t->bytes=bytes;
  return t;
}
static void page_register(ick_array *a,struct ick_page_table *t)
{
  struct ick_page_table **p=page_find(a);
  t->next=*p; *p=t; a->data.tail=NULL;
}
static int page_release(ick_array *a)
{
  struct ick_page_table **p,*t;
  size_t i;
  if (!array_pages || !a->rank || !a->dims || a->data.tail) return 0;
  p=page_find(a); t=*p;
  if (!t) return 0;
  *p=t->next;
  for (i=0;i<t->count;++i) if (!--t->pages[i]->refs) free(t->pages[i]);
  free(t); free(a->dims); return 1;
}
/* Conversion occurs only with unique contiguous backing. On resource
 * failure leave the original descriptor unchanged. */
static int page_convert(unsigned type,ick_array *a)
{
  size_t width=type==ick_TAIL?sizeof(ick_type16):sizeof(ick_type32);
  size_t bytes,i,n;
  unsigned char *data;
  struct ick_page_table *t;
  if (!array_pages || a->rank!=1 || !a->dims ||
      a->dims[0]>SIZE_MAX/width || a->dims[0]>INT_MAX) return 0;
  bytes=a->dims[0]*width;
  if (bytes<32768 || *shared_find(a->dims)) return 0;
  if (*page_find(a)) return 1;
  t=page_table_new(a->dims,bytes); if (!t) return 0;
  data=type==ick_TAIL?(unsigned char*)a->data.tail:(unsigned char*)a->data.hybrid;
  for (i=0;i<t->count;++i) {
    t->pages[i]=page_new();
    if (!t->pages[i]) {
      while (i) free(t->pages[--i]);
      free(t); return 0;
    }
    n=bytes-i*ICK_PAGE_BYTES; if (n>ICK_PAGE_BYTES) n=ICK_PAGE_BYTES;
    memcpy(t->pages[i]->data.bytes,data+i*ICK_PAGE_BYTES,n);
  }
  free(data); page_register(a,t); return 1;
}
static int page_snapshot(unsigned type,ick_array *a,ick_array *saved)
{
  struct ick_page_table *t,*copy;
  size_t i,*dims;
  if (!array_pages || !a->rank || !a->dims) return 0;
  t=a->data.tail?NULL:*page_find(a);
  if (!t) {
    if (!page_convert(type,a)) return 0;
    t=*page_find(a);
  }
  for (i=0;i<t->count;++i) if (t->pages[i]->refs==SIZE_MAX) return 0;
  dims=malloc(sizeof *dims); if (!dims) return 0;
  *dims=*a->dims;
  copy=page_table_new(dims,t->bytes);
  if (!copy) { free(dims); return 0; }
  for (i=0;i<t->count;++i) { copy->pages[i]=t->pages[i]; ++copy->pages[i]->refs; }
  saved->rank=1; saved->dims=dims; page_register(saved,copy); return 1;
}
/* Contiguous fallback for consumers of a raw array pointer. Preserve
 * dimensions and snapshot owners while releasing only this page table. */
static void page_materialize(unsigned type,ick_array *a)
{
  struct ick_page_table **p,*t;
  unsigned char *data;
  size_t i,n;
  if (!array_pages || !a->rank || !a->dims || a->data.tail) return;
  p=page_find(a); t=*p; if (!t) return;
  data=malloc(t->bytes);
  if (!data) ick_lose(IE241,ick_lineno,(const char*)NULL);
  for (i=0;i<t->count;++i) {
    n=t->bytes-i*ICK_PAGE_BYTES; if (n>ICK_PAGE_BYTES) n=ICK_PAGE_BYTES;
    memcpy(data+i*ICK_PAGE_BYTES,t->pages[i]->data.bytes,n);
    if (!--t->pages[i]->refs) free(t->pages[i]);
  }
  *p=t->next; free(t);
  if (type==ick_TAIL) a->data.tail=(ick_type16*)data;
  else a->data.hybrid=(ick_type32*)data;
}
static void *page_access(unsigned type,ick_array *a,size_t index,int write)
{
  struct ick_page_table *t;
  struct ick_page *p,*q;
  size_t width=type==ick_TAIL?sizeof(ick_type16):sizeof(ick_type32);
  size_t offset,k;
  if (!array_pages || !a->rank || !a->dims || a->data.tail) return NULL;
  t=*page_find(a); if (!t) return NULL;
  offset=index*width; k=offset/ICK_PAGE_BYTES; offset%=ICK_PAGE_BYTES;
  p=t->pages[k];
  if (write && p->refs>1) {
    q=page_new();
    if (!q) ick_lose(IE241,ick_lineno,(const char*)NULL);
    memcpy(q->data.bytes,p->data.bytes,ICK_PAGE_BYTES);
    --p->refs; t->pages[k]=p=q;
  }
  return type==ick_TAIL?(void*)&p->data.tail[offset/width]:
                       (void*)&p->data.hybrid[offset/width];
}
