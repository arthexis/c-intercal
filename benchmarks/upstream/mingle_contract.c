/* Differential MINGLE validation, including binary operand-width error. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int ick_Base=2,ick_Small_digits=16,ick_Large_digits=32,ick_lineno=1;
extern unsigned int ick_mingle(unsigned int,unsigned int);
extern unsigned int stock_mingle(unsigned int,unsigned int);
#ifdef TEST_MINGLE_CONST
extern unsigned int ick_mingle_const(unsigned int,unsigned int,unsigned int);
#endif
static uint32_t seed=0x97531aceu;
static uint32_t next(void){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
static unsigned long checks;
static void check(uint32_t r,uint32_t s){
    uint64_t expect=0,fac=1;
    uint32_t a=r,b=s;
    for(int i=0;i<ick_Small_digits;++i){
        expect+=fac*(b%ick_Base);b/=ick_Base;fac*=ick_Base;
        expect+=fac*(a%ick_Base);a/=ick_Base;fac*=ick_Base;
    }
    if(ick_mingle(r,s)!=expect || stock_mingle(r,s)!=expect){
        fprintf(stderr,"mingle mismatch base %d %u %u\n",ick_Base,r,s);abort();
    }
#ifdef TEST_MINGLE_CONST
    if(ick_Base==2 && (ick_mingle_const(r,stock_mingle(0,s),1)!=expect ||
                       ick_mingle_const(s,stock_mingle(r,0),0)!=expect)) abort();
#endif
    ++checks;
}
int main(int argc,char **argv){
    if(argc>1){
        unsigned int (*fn)(unsigned int,unsigned int)=strcmp(argv[1],"stock")==0?stock_mingle:ick_mingle;
        fn(65536u,1u);return 99;
    }
    static const int sizes[]={0,0,16,10,8,6,6,5};
    for(ick_Base=2;ick_Base<=7;++ick_Base){
        uint32_t limit=1;
        ick_Small_digits=sizes[ick_Base];ick_Large_digits=2*ick_Small_digits;
        for(int i=0;i<ick_Small_digits;++i)limit*=ick_Base;
        for(unsigned i=0;i<100000;++i){uint32_t a=next()%limit,b=next()%limit;check(a,b);check(a,0);check(0,b);check(a,limit-1);}
        check(limit-1,limit-1);
    }
    printf("%lu MINGLE comparisons passed (bases 2..7)\n",checks);
    return 0;
}
