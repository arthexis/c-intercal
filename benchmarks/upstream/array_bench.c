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
    if(argc!=3 && argc!=5)return 2;
    int cow=!strcmp(argv[1],"cow"),adaptive=!strcmp(argv[1],"adaptive"),paged=!strcmp(argv[1],"page"),automatic=!strcmp(argv[1],"auto");
    unsigned n=argc==5?(unsigned)strtoul(argv[3],NULL,10):65536;
    unsigned depth=argc==5?(unsigned)strtoul(argv[4],NULL,10):64;
    unsigned rounds=depth==1?12800:200;
    if(!n || !depth || depth>64 || n>65536)return 2;
    int mode=!strcmp(argv[2],"read")?0:!strcmp(argv[2],"one-write")?1:!strcmp(argv[2],"all-write")?2:!strcmp(argv[2],"dense")?3:-1;
    if(mode<0)return 2;
    ick_stashinit();if(cow)ick_array_cow_enable();if(adaptive||paged||automatic)ick_array_adaptive_enable();if(paged)ick_array_pages_enable();if(automatic)ick_array_auto_enable();
    ick_resize(ick_TAIL,&a,0,1u,(size_t)n);
    for(unsigned i=1;i<=n;i++)PUT(a,i,(ick_type16)i);
    for(unsigned r=0;r<rounds;r++){
      PUT(a,1,7);
      for(unsigned i=0;i<depth;i++){
        ick_stash(ick_TAIL,0,&a,NULL);
        checksum+=GET(a,1);expected+=mode>=2?7+i:7;
        if(mode>=2)PUT(a,1,8+i);
        if(mode==3)for(unsigned k=2049;k<=n;k+=2048)PUT(a,k,8+i);
      }
      if(mode==1)PUT(a,1,99);
      for(unsigned i=depth;i>0;i--){
        ick_retrieve(&a,ick_TAIL,0,0,NULL);
        checksum+=GET(a,1);expected+=mode>=2?6+i:7;
        if(mode==3)for(unsigned k=2049;k<=n;k+=2048)assert(GET(a,k)==(i==1?(ick_type16)k:6+i));
      }
      assert(!ick_first && GET(a,1)==7);
    }
    assert(checksum==expected);
    if(paged||automatic)ick_aref(ick_TAIL,&a,1u,1u);
    free(a.dims);free(a.data.tail);ick_stashinit();
    printf("%llu\n",(unsigned long long)checksum);
    return 0;
}
