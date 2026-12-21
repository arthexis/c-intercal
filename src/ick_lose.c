/*
 *
 * NAME
 *    ick_lose.c -- report INTERCAL compile- or run-time error
 */
// SPDX-FileCopyrightText: (C) Eric S. Raymond <esr@thyrsus.com>
// SPDX-License-Identifier: GPL-2.0-or-later
/*LINTLIBRARY*/
#include "config.h"
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
#include <string.h>
#include "ick.h"        /* ugh, just for bool */
#include "ick_lose.h"

bool ick_coreonerr; /* AIS */
bool ick_checkforbugs; /* AIS */

/* Error messages use only %s and %d substitutions.  Interpret those
 * explicitly so that message text is never passed to fprintf as a format
 * string.  Unknown conversions are printed literally. */
static void print_message(const char *message, int n, const char *s)
{
    const char *p = message;

    while (*p)
    {
        if (*p != '%')
        {
            (void) fputc((unsigned char)*p++, stderr);
            continue;
        }

        switch (p[1])
        {
        case 's':
            (void) fputs(s ? s : "(null)", stderr);
            p += 2;
            break;
        case 'd':
            (void) fprintf(stderr, "%d", n);
            p += 2;
            break;
        case '%':
            (void) fputc('%', stderr);
            p += 2;
            break;
        case '\0':
            (void) fputc('%', stderr);
            ++p;
            break;
        default:
            (void) fputc('%', stderr);
            (void) fputc((unsigned char)p[1], stderr);
            p += 2;
            break;
        }
    }
}

/*@-formatconst@*/
void ick_lose(const char *m, int n, const char *s)
{
    size_t message_length = m ? strlen(m) : 0;

    (void) fflush(stdout); /* AIS: To stop stdout getting muddled with stderr*/
    if (message_length >= 3)
    {
        (void) fprintf(stderr,
		       "ICL%c%c%cI\t",
		       m[0], m[1], m[2]);
    }
    else
    {
        (void) fprintf(stderr, "ICL???I\t");
    }
    if (message_length >= 4)
    {
        print_message(m + 4, n, s);
    }
    else if (s)
    {
        (void) fprintf(stderr, "\t%d\n", n);
    }
    else
    {
        (void) fprintf(stderr, "\n");
    }
    (void) fprintf(stderr, "        CORRECT SOURCE AND RESUBNIT\n");
    if (message_length >= 3 && atoi(m) == 778 && ick_coreonerr) /* AIS */
    {
      /* AIS: Dump core. */
      (void) raise(SIGABRT);
    }
    if (message_length >= 3)
        exit(atoi(m));
    else
        exit(1);
}

/* AIS: This function reports potential bugs. It's paraphrased from ick_lose. */
void ick_lwarn(const char *m, int n, const char *s)
{
  size_t message_length = m ? strlen(m) : 0;

  if(!ick_checkforbugs) return; /* Don't report a potential bug without -l */
  (void) fflush(stdout);
  if (message_length >= 3)
  {
    (void) fprintf(stderr,
		 "ICL%c%c%cW\t",
		 m[0],m[1],m[2]);
  }
  else
  {
    (void) fprintf(stderr, "ICL???W\t");
  }
  if (message_length >= 4)
  {
    print_message(m + 4, n, s);
  }
  else if (s)
  {
    (void) fprintf(stderr, "\t%d\n", n);
  }
  else
  {
    (void) fprintf(stderr, "\n");
  }
  (void) fputs("        RECONSIDER SOURCE AND RESUBNIT\n\n", stderr);
  /* Don't exit. This is not any error except one not causing immediate
     termination of program execution. */
}
/*@=formatconst@*/

/* ick_lose.c ends here */
