/* Standalone, correctness-checked operator microbenchmark. GPL-2.0-or-later. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
int ick_Base=2,ick_Small_digits=16,ick_Large_digits=32,ick_lineno=1;
extern unsigned int ick_iselect(unsigned int,unsigned int);
extern unsigned int ick_mingle(unsigned int,unsigned int);
#ifdef TEST_MINGLE_CONST
extern unsigned int ick_mingle_const(unsigned int,unsigned int,unsigned int);
#endif
static uint32_t state=0x2759ab13u;
static uint32_t next(void){state^=state<<13;state^=state>>17;state^=state<<5;return state;}
static uint32_t select_ref(uint32_t r,uint32_t m){
  uint32_t v=0;unsigned j=0;
  for(unsigned i=0;i<32;++i)if(m&(1u<<i))v|=((r>>i)&1u)<<j++;
  return v;
}
static uint32_t mingle_ref(uint32_t r,uint32_t s){
  uint32_t v=0;
  for(unsigned i=0;i<16;++i){v|=((r>>i)&1u)<<(2*i+1);v|=((s>>i)&1u)<<(2*i);}
  return v;
}
#define N 4096
#define REPS 256
static uint32_t r[N],s[N];
static uint64_t ns(void){struct timespec t;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void measure(const char *kind,int density,int mingle){
  uint64_t expect=0;
  for(unsigned i=0;i<N;++i){
    r[i]=next();
    if(mingle){r[i]&=65535;s[i]=mingle==2?0x1234u:next()&65535;}
    else if(density<0)s[i]=0xffffu;
    else {s[i]=0;for(int j=0;j<density;){uint32_t bit=1u<<(next()%32);if(!(s[i]&bit)){s[i]|=bit;++j;}}}
    uint32_t e=mingle?mingle_ref(r[i],s[i]):select_ref(r[i],s[i]);
    uint32_t actual=mingle?ick_mingle(r[i],s[i]):ick_iselect(r[i],s[i]);
    if(actual!=e){fprintf(stderr,"mismatch %s %d\n",kind,density);exit(1);}
    expect+=e;
  }
  expect*=REPS;
  for(int trial=0;trial<3;++trial){
    uint64_t sum=0,start=ns();
#ifdef TEST_MINGLE_CONST
    if(mingle==2){unsigned pattern=mingle_ref(0,0x1234u);for(unsigned j=0;j<REPS;++j)for(unsigned i=0;i<N;++i)sum+=ick_mingle_const(r[i],pattern,1);}
    else
#endif
    if(mingle){for(unsigned j=0;j<REPS;++j)for(unsigned i=0;i<N;++i)sum+=ick_mingle(r[i],s[i]);}
    else{for(unsigned j=0;j<REPS;++j)for(unsigned i=0;i<N;++i)sum+=ick_iselect(r[i],s[i]);}
    uint64_t elapsed=ns()-start;
    if(sum!=expect)abort();
    printf("%s,%d,%d,%u,%llu,%llu\n",kind,density,trial,N*REPS,(unsigned long long)elapsed,(unsigned long long)sum);
  }
}
int main(void){
  int densities[]={0,1,4,8,16,24,31,32,-1};
  puts("operator,density,trial,calls,cpu_ns,checksum");
  for(unsigned i=0;i<sizeof densities/sizeof densities[0];++i)measure("select",densities[i],0);
  measure("mingle",16,1);
  measure("mingle-constant",16,2);
  return 0;
}
