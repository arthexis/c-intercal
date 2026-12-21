/* feh.h -- compilation functions used by perpetrate.c and ick.y */

/*@partial@*/ extern node *newnode(void);
/*@partial@*/ extern node *cons(int type, /*@null@*/ /*@keep@*/ node *car, /*@null@*/ /*@keep@*/ node *cdr);
extern unsigned long intern(int type, unsigned long index);
extern void checklabel(int label);
extern void treset(void);
/*@out@*/ /*@dependent@*/ extern tuple *newtuple(void);
extern void tupleswap(int,int); /* AIS */
extern void ppinit(int); /* AIS */
extern void typecast(node *np);
extern void codecheck(void);
extern void optimize(node *np);
/*@observer@*/ /*@null@*/ extern const char *nameof(int value, const assoc table[]);
extern void emit(tuple *tn, FILE *fp);
extern void emittextlines(FILE *fp);
extern void prepare_callback_ids(void);
extern bool stable_callback_ids_ready(void);
extern void emitslatproto(FILE *fp); /* AIS: emit prototypes for /-functions */
extern void emitslat(FILE* fp); /* AIS: emit bodies of /-functions */
extern int  comefromsearch(tuple *tn, unsigned int index); /* AIS */
extern void explexpr(node* np, FILE* fp); /* AIS */
extern void prexpr(node *np, FILE* fp, int freenode); /* AIS: destaticed */
extern void checknodeactbits(node *np); /* AIS */
extern void optimizef(void); /* AIS */
extern void nodefree(/*@keep@*/ /*@null@*/ node* np); /* AIS */
extern unsigned long varextern(unsigned long intern, int vartype); /* AIS */
extern node *nodecopy(const node*); /* AIS */
extern bool nodessame(/*@observer@*/ const node*, /*@observer@*/ const node*); /* AIS */

extern node *optdebugnode; /* AIS */
extern const char **enablers; /* AIS: so that there can be an element before the
			         ick_first element of the ick_array (UNKNOWN is element
			         -1, just to cause a bit more confusion) */
extern const assoc vartypes[];

extern unsigned long native_fixed_shape(const node *a,int site);
extern bool native_induction_bounds(const node *a,const node *v,int site);
extern bool native_loop_bounds(const node *a,const node *v,int site);
extern bool native_unique_array(const node *v);
extern bool native_small_array(const node *v);
extern bool native_local(int type,unsigned long index);
extern bool native_never_ignored(int type,unsigned long index);
extern bool native_alias_hint(const node *n,unsigned long *callback,unsigned long *target);
extern bool native_unbound_index(int type,unsigned long index);
extern bool native_plain_scalar(const node *np);
struct native_flow_edge {
  int kind, dest, opcode;
  unsigned char direct_entry;
  int safe_overflow, shallow, binary_branch, dead_store;
  int induction_type, induction_overflow;
  unsigned int fusion_label;
  int overflow_range;
  unsigned long induction_index, induction_lo, induction_hi;
  int snapshot_kind, snapshot_site, snapshot_type;
  unsigned long snapshot_index, snapshot_element;
  int array_type;
  unsigned long array_index, array_limit;
  unsigned long value;
};
extern struct native_flow_edge *native_edges;
struct native_scan_region {
  unsigned long array, index, limit, step;
  int out_line;
};
extern struct native_scan_region *native_scans;
struct native_mark_region {
  unsigned long array, index, limit, stride, value;
  int store_line;
};
extern struct native_mark_region *native_marks;
extern int native_flow_prefix;
extern int native_arithmetic_prefix; /* eligible user tuple count */
extern bool useprintflow; /* AIS */

/* feh.h ends here */
