/* Independent linker instrumentation, not used for timing samples. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
static uint64_t calls,bytes;
extern void *__real_malloc(size_t);
extern void *__real_calloc(size_t,size_t);
extern void *__real_realloc(void*,size_t);
void *__wrap_malloc(size_t n){calls++;bytes+=n;return __real_malloc(n);}
void *__wrap_calloc(size_t n,size_t s){calls++;bytes+=(uint64_t)n*s;return __real_calloc(n,s);}
void *__wrap_realloc(void*p,size_t n){calls++;bytes+=n;return __real_realloc(p,n);}
__attribute__((destructor)) static void report(void){
    fprintf(stderr,"ALLOC %llu %llu\n",(unsigned long long)calls,(unsigned long long)bytes);
}
