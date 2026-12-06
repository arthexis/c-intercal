/* Automatic policy transitions, with independent value assertions. */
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
const char *ick_globalargv0="auto-storage";
#define PUT(a,i,v) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,1)=v)
#define GET(a,i) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,0))
int main(void){
  ick_array a={0},small={0},b={0};unsigned paged=0;
  ick_stashinit();ick_array_adaptive_enable();ick_array_auto_enable();
  ick_resize(ick_TAIL,&a,0,1u,(size_t)65537);
  ick_resize(ick_TAIL,&small,0,1u,(size_t)256);
  ick_resize(ick_TAIL,&b,0,1u,(size_t)65537);
  PUT(small,1,42);ick_stash(ick_TAIL,1,&small,NULL);
  assert(small.data.tail && small.dims!=ick_first->save.a->dims);
  PUT(small,1,99);ick_retrieve(&small,ick_TAIL,1,0,NULL);assert(GET(small,1)==42);
  for(unsigned i=1;i<=65537;i++){PUT(a,i,7);PUT(b,i,11);}
  for(unsigned i=0;i<8;i++){ick_stash(ick_TAIL,0,&a,NULL);assert(a.data.tail);}
  for(unsigned i=0;i<8;i++)ick_retrieve(&a,ick_TAIL,0,0,NULL);
  for(unsigned i=0;i<16;i++){
    ick_stash(ick_TAIL,0,&a,NULL);if(!a.data.tail)paged++;
    PUT(a,2049,100+i);assert(GET(a,65537)==7);
  }
  assert(paged>=8);
  /* Nonlocal writes demote the active owner, saved pages remain valid. */
  for(unsigned i=0;i<8;i++){
    ick_stash(ick_TAIL,0,&a,NULL);
    for(unsigned k=1;k<=65537;k+=2048)PUT(a,k,200+i);
  }
  assert(a.data.tail);
  for(unsigned i=8;i>0;i--){
    ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(GET(a,2049)==(i==1?115:198+i));
  }
  for(unsigned i=16;i>0;i--){
    ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(GET(a,2049)==(i==1?7:98+i));
  }
  assert(GET(a,65537)==7 && !ick_first && GET(b,2049)==11);
  /* Restore a localized pattern after demotion, then materialize. */
  paged=0;
  for(unsigned i=0;i<16;i++){
    ick_stash(ick_TAIL,0,&a,NULL);if(!a.data.tail)paged++;
    PUT(a,65537,50+i);
  }
  assert(paged>=8);
  *(ick_type16*)ick_aref(ick_TAIL,&a,1u,1u)=99;assert(a.data.tail);
  for(unsigned i=16;i>0;i--){
    ick_retrieve(&a,ick_TAIL,0,0,NULL);
    assert(GET(a,1)==7 && GET(a,65537)==(i==1?7:48+i));
  }
  /* Repeated sparse nested rounds should retain a paged root rather
   * than convert a fresh contiguous root every time. */
  unsigned retained=0;
  for(unsigned round=0;round<8;round++){
    for(unsigned i=0;i<16;i++){
      ick_stash(ick_TAIL,0,&a,NULL);
      *(ick_type16*)ick_aref1_literal(ick_TAIL,&a,2049,1)=100+i;
    }
    for(unsigned i=16;i>0;i--){
      ick_retrieve(&a,ick_TAIL,0,0,NULL);
      assert(GET(a,2049)==(i==1?7:98+i));
    }
    if(!a.data.tail)retained++;
    assert(!ick_first && GET(a,65537)==7);
  }
  assert(retained>=6);
  /* Resize invalidates locality history even for the same shape. */
  ick_resize(ick_TAIL,&a,0,1u,(size_t)65537);
  PUT(a,1,7);
  ick_stash(ick_TAIL,0,&a,NULL);assert(a.data.tail);
  ick_retrieve(&a,ick_TAIL,0,0,NULL);assert(GET(a,1)==7);
  ick_aref(ick_TAIL,&a,1u,1u);
  free(a.dims);free(a.data.tail);free(b.dims);free(b.data.tail);
  free(small.dims);free(small.data.tail);ick_stashinit();
  puts("automatic storage transition contract passed");return 0;
}
