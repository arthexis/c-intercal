/* Integrated page ownership and materialization contract. */
#define MULTITHREAD 0
#define OVEROPUSED 1
#include "abcess.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
int ick_Base=2,ick_Small_digits=16,ick_Large_digits=32;
unsigned int ick_Max_small=65535u,ick_Max_large=UINT32_MAX;
int ick_lineno=1,ick_wimp_mode=1,ick_instapipe=0;
const char *ick_globalargv0="page-contract";
#define PUT(a,i,v) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,1)=v)
#define GET(a,i) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,0))
#define WPUT(a,i,v) (*(ick_type32*)ick_aref1(ick_HYBRID,&a,i,1)=v)
#define WGET(a,i) (*(ick_type32*)ick_aref1(ick_HYBRID,&a,i,0))
int main(void){
  ick_array a={0},b={0},w={0};
  ick_stashinit();ick_array_adaptive_enable();ick_array_pages_enable();
  ick_resize(ick_TAIL,&a,0,1u,(size_t)65537);
  ick_resize(ick_TAIL,&b,0,1u,(size_t)16);
  ick_resize(ick_HYBRID,&w,0,1u,(size_t)16385);
  for(unsigned i=1;i<=65537;i++)PUT(a,i,7);
  for(unsigned i=1;i<=16385;i++)WPUT(w,i,0xfeedbeefu);
  PUT(b,1,11);
  for(unsigned j=0;j<100;j++){
    ick_stash(ick_TAIL,0,&a,NULL);assert(!a.data.tail);
    ick_stash(ick_HYBRID,0,&w,NULL);assert(!w.data.hybrid);
    ick_stash(ick_TAIL,1,&b,NULL);assert(b.data.tail);
    ick_stash(ick_TAIL,0,&a,NULL);
    PUT(a,2048,91);PUT(a,2049,92);PUT(a,65537,93);
    WPUT(w,1024,1);WPUT(w,1025,2);WPUT(w,16385,3);
    ick_retrieve(&a,ick_TAIL,0,1,NULL);
    assert(GET(a,2048)==91 && GET(a,65537)==93);
    /* Legacy raw pointer materializes only the active owner. */
    *(ick_type16*)ick_aref(ick_TAIL,&a,1u,1u)=42;
    assert(a.data.tail && GET(a,2049)==92);
    ick_resize(ick_TAIL,&a,0,2u,(size_t)2,(size_t)3);
    ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(!a.data.tail && a.rank==1 && a.dims[0]==65537);
    assert(GET(a,1)==7 && GET(a,2048)==7 && GET(a,2049)==7 && GET(a,65537)==7);
    ick_retrieve(&w,ick_HYBRID,0,0,NULL);
    assert(WGET(w,1024)==0xfeedbeefu && WGET(w,1025)==0xfeedbeefu && WGET(w,16385)==0xfeedbeefu);
    ick_retrieve(&b,ick_TAIL,1,0,NULL);assert(GET(b,1)==11 && !ick_first);
  }
  ick_stash(ick_TAIL,0,&a,NULL);
  ick_binin(ick_TAIL,&a,0);assert(a.data.tail);
  ick_retrieve(&a,ick_TAIL,0,0,NULL);assert(GET(a,1)==7);
  /* All descriptors end contiguous, then release normally. */
  ick_aref(ick_TAIL,&a,1u,1u);
  ick_aref(ick_HYBRID,&w,1u,1u);
  free(a.dims);free(a.data.tail);free(b.dims);free(b.data.tail);
  free(w.dims);free(w.data.hybrid);ick_stashinit();
  puts("integrated page contract passed");return 0;
}
