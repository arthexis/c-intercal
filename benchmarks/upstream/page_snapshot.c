/* Isolated page-granular COW experiment, not linked into INTERCAL.
 * Uses explicit indexed access; no contiguous writable pointer ABI.
 * GPL-2.0-or-later. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct page { unsigned refs; uint16_t data[]; } page;
typedef struct array { size_t n,step,count; page **p; } array;
static void *alloc(size_t n){void *p=malloc(n);if(!p)abort();return p;}
static size_t length(const array *a,size_t i){
    size_t remain=a->n-i*a->step;return remain<a->step?remain:a->step;
}
static page *newpage(size_t n){
    page *p=alloc(sizeof *p+n*sizeof(uint16_t));p->refs=1;return p;
}
static array make(size_t n,size_t step){
    array a={n,step,(n+step-1)/step,NULL};a.p=alloc(a.count*sizeof *a.p);
    for(size_t i=0;i<a.count;i++)a.p[i]=newpage(length(&a,i));
    return a;
}
static array snapshot(const array *a){
    array b=*a;b.p=alloc(b.count*sizeof *b.p);
    for(size_t i=0;i<b.count;i++){b.p[i]=a->p[i];assert(b.p[i]->refs<UINT32_MAX);b.p[i]->refs++;}
    return b;
}
static void release(array *a){
    for(size_t i=0;i<a->count;i++)if(!--a->p[i]->refs)free(a->p[i]);
    free(a->p);a->p=NULL;
}
static uint16_t get(const array *a,size_t i){assert(i<a->n);return a->p[i/a->step]->data[i%a->step];}
static void put(array *a,size_t i,uint16_t value){
    assert(i<a->n);size_t k=i/a->step;page *p=a->p[k];
    if(p->refs>1){
        page *q=newpage(length(a,k));memcpy(q->data,p->data,length(a,k)*sizeof(uint16_t));
        --p->refs;a->p[k]=p=q;
    }
    p->data[i%a->step]=value;
}
int main(int argc,char **argv){
    if(argc!=3)return 2;
    const size_t n=65537; /* deliberately partial last page */
    size_t step=!strcmp(argv[1],"page")?2048:n;
    int dense=!strcmp(argv[2],"dense"),read=!strcmp(argv[2],"read");
    array a=make(n,step),stack[64];uint64_t sum=0,expect=0;
    for(size_t i=0;i<n;i++)put(&a,i,7);
    for(unsigned r=0;r<100;r++){
        for(unsigned i=0;i<64;i++){
            stack[i]=snapshot(&a);
            assert(get(&a,n-1)==7);
            if(!read){
                put(&a,0,8+i);
                if(dense)for(size_t j=2048;j<n-1;j+=2048)put(&a,j,8+i);
            }
        }
        for(unsigned i=64;i>0;i--){
            release(&a);a=stack[i-1];
            sum+=get(&a,0);expect+=read?7:6+i;
            assert(get(&a,n-1)==7);
            if(dense)for(size_t j=2048;j<n-1;j+=2048)assert(get(&a,j)==6+i);
        }
        assert(get(&a,0)==7);
    }
    assert(sum==expect);release(&a);printf("%llu\n",(unsigned long long)sum);return 0;
}
