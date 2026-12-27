/* Τυπώνει όσα λέει ο "πυρήνας" στη glibc: χαρακτηριστικά CPU και διεύθυνση vDSO (Μέρος 3, ερ. 1b). */
#include <sys/auxv.h>
#include <stdio.h>
int main(){printf("HWCAP=%lx HWCAP2=%lx SYSINFO_EHDR=%lx\n",getauxval(AT_HWCAP),getauxval(AT_HWCAP2),getauxval(33));}
