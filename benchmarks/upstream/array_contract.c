/* Closed-program array ownership contract; GPL-2.0-or-later. */
#define MULTITHREAD 0
#define OVEROPUSED 1
#include "abcess.h"
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
int ick_Base=2,ick_Small_digits=16,ick_Large_digits=32;
unsigned int ick_Max_small=65535u,ick_Max_large=UINT32_MAX;
int ick_lineno=1,ick_wimp_mode=1,ick_instapipe=0;
const char *ick_globalargv0="array-contract";
#define PUT(a,i,v) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,1)=v)
#define GET(a,i) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,0))
int main(int argc,char **argv) {
    ick_array a={0},b={0},w={0};
    int cow=argc>1 && !strcmp(argv[1],"cow");
    int adaptive=argc>1 && !strcmp(argv[1],"adaptive");
    ick_stashinit();if(cow)ick_array_cow_enable();if(adaptive)ick_array_adaptive_enable();
    ick_resize(ick_TAIL,&a,0,1u,(size_t)16);
    ick_resize(ick_TAIL,&b,0,1u,(size_t)8);
    ick_resize(ick_HYBRID,&w,0,2u,(size_t)3,(size_t)4);
    PUT(a,1,7); PUT(b,1,11);
    *(ick_type32*)ick_aref(ick_HYBRID,&w,2u,3u,4u)=0xfeedbeefu;
    for(unsigned i=0;i<100;i++){
      ick_stash(ick_TAIL,0,&a,NULL);ick_stash(ick_TAIL,1,&b,NULL);
      ick_stash(ick_HYBRID,0,&w,NULL);
      if(cow)assert(ick_first->save.a->dims==w.dims);
      ick_stash(ick_TAIL,0,&a,NULL);
      if(cow)assert(ick_first->save.a->data.tail==a.data.tail);
      assert(GET(a,1)==7);
      PUT(a,1,99);
      assert(ick_first->save.a->data.tail[0]==7);
      ick_retrieve(&a,ick_TAIL,0,1,NULL);assert(GET(a,1)==99);
      ick_resize(ick_TAIL,&a,1,1u,(size_t)32);assert(a.dims[0]==16);
      ick_resize(ick_TAIL,&a,0,2u,(size_t)2,(size_t)3);
      *(ick_type16*)ick_aref(ick_TAIL,&a,2u,2u,3u)=88;
      ick_retrieve(&a,ick_TAIL,0,0,NULL);assert(a.rank==1 && a.dims[0]==16 && GET(a,1)==7);
      PUT(b,1,22);ick_retrieve(&b,ick_TAIL,1,0,NULL);assert(GET(b,1)==11);
      *(ick_type32*)ick_aref(ick_HYBRID,&w,2u,3u,4u)=0;
      ick_retrieve(&w,ick_HYBRID,0,0,NULL);
      assert(*(ick_type32*)ick_aref(ick_HYBRID,&w,2u,3u,4u)==0xfeedbeefu);
      assert(!ick_first);
    }
    /* Read-only retrieval of same shared backing must leave one owner. */
    for(unsigned i=0;i<100;i++)ick_stash(ick_TAIL,0,&a,NULL);
    for(unsigned i=0;i<100;i++)ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(GET(a,1)==7 && !ick_first);
    /* Bulk binary input detaches; ignored input still consumes bytes. */
    ick_stash(ick_TAIL,0,&a,NULL);
    ick_binin(ick_TAIL,&a,0);ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(GET(a,1)==7);
    free(a.dims);free(a.data.tail);free(b.dims);free(b.data.tail);
    free(w.dims);free(w.data.hybrid);
    if(adaptive){
      ick_array large={0};
      ick_resize(ick_TAIL,&large,0,1u,(size_t)4096);
      PUT(large,1,7);
      unsigned eager=0,shared=0;
      for(unsigned i=0;i<64;i++){
        ick_stash(ick_TAIL,3,&large,NULL);
        if(ick_first->save.a->dims==large.dims)shared++;else eager++;
        PUT(large,1,99);
        ick_retrieve(&large,ick_TAIL,3,0,NULL);assert(GET(large,1)==7);
      }
      assert(eager>shared && shared>=3);
      /* Recover from mutation-heavy history when snapshots go read-only. */
      shared=0;
      for(unsigned i=0;i<128;i++){
        ick_stash(ick_TAIL,3,&large,NULL);
        if(ick_first->save.a->dims==large.dims)shared++;
        ick_retrieve(&large,ick_TAIL,3,0,NULL);assert(GET(large,1)==7);
      }
      assert(shared>64);
      /* More than cache capacity: overflow allocations still independent. */
      for(unsigned i=0;i<100;i++)ick_stash(ick_TAIL,3,&large,NULL);
      PUT(large,1,99);
      for(unsigned i=0;i<100;i++){ick_retrieve(&large,ick_TAIL,3,0,NULL);assert(GET(large,1)==7);}
      assert(!ick_first);free(large.dims);free(large.data.tail);
    }
    ick_stashinit();
    puts("array ownership contract passed");return 0;
}
