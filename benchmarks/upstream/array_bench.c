/* Snapshot benchmark, GPL-2.0-or-later. */
#define MULTITHREAD 0
#define OVEROPUSED 1
#include "abcess.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int ick_Base=2,ick_Small_digits=16,ick_Large_digits=32;
unsigned int ick_Max_small=65535u,ick_Max_large=UINT32_MAX;
int ick_lineno=1,ick_wimp_mode=1,ick_instapipe=0;
const char *ick_globalargv0="array-bench";
#define PUT(a,i,v) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,1)=v)
#define GET(a,i) (*(ick_type16*)ick_aref1(ick_TAIL,&a,i,0))
int main(int argc,char **argv) {
    ick_array a={0};uint64_t checksum=0,expected=0;
    if(argc!=3)return 2;
    int cow=!strcmp(argv[1],"cow");
    int mode=!strcmp(argv[2],"read")?0:!strcmp(argv[2],"one-write")?1:!strcmp(argv[2],"all-write")?2:-1;
    if(mode<0)return 2;
    ick_stashinit();if(cow)ick_array_cow_enable();
    ick_resize(ick_TAIL,&a,0,1u,(size_t)65536);
    for(unsigned i=1;i<=65536;i++)PUT(a,i,(ick_type16)i);
    for(unsigned r=0;r<200;r++){
      PUT(a,1,7);
      for(unsigned i=0;i<64;i++){
        ick_stash(ick_TAIL,0,&a,NULL);
        checksum+=GET(a,1);expected+=mode==2?7+i:7;
        if(mode==2)PUT(a,1,8+i);
      }
      if(mode==1)PUT(a,1,99);
      for(unsigned i=64;i>0;i--){
        ick_retrieve(&a,ick_TAIL,0,0,NULL);
        checksum+=GET(a,1);expected+=mode==2?6+i:7;
      }
      assert(!ick_first && GET(a,1)==7);
    }
    assert(checksum==expected);
    free(a.dims);free(a.data.tail);
    printf("%llu\n",(unsigned long long)checksum);
    return 0;
}
