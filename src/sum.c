/*
 * sum.c - Άθροισμα 1 + 2 + ... + N με βρόχο (Μέρος 1, ερώτημα 3).
 *
 * Χρήση: ./sum N
 *
 * Το N δίνεται ως όρισμα γραμμής εντολών, ώστε να περνάει στον gem5 με -o "N".
 * Το άθροισμα είναι 64-bit: για N > 92681 δεν χωράει σε 32-bit int.
 */
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char *argv[])
{
    if (argc != 2) {
        fprintf(stderr, "Usage: %s N\n", argv[0]);
        return 1;
    }

    long n = strtol(argv[1], NULL, 10);
    long sum = 0;

    for (long i = 1; i <= n; i++)
        sum += i;

    printf("N=%ld sum=%ld\n", n, sum);
    return 0;
}
