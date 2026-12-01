/*  zpipe streaming file compressor v2.01

(C) 2010, Dell Inc.
    Written by Matt Mahoney, matmahoney@yahoo.com, Oct. 14, 2010.

    LICENSE

    This program is free software; you can redistribute it and/or
    modify it under the terms of the GNU General Public License as
    published by the Free Software Foundation; either version 3 of
    the License, or (at your option) any later version.

    This program is distributed in the hope that it will be useful, but
    WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
    General Public License for more details.
    Visit <http://www.gnu.org/copyleft/gpl.html>.

MODIFIED by Franco Corbelli for zpaqfranz (https://github.com/fcorbelli):

2022-09  linked to libzpaq 7.15. The method was always "5", whatever the
         option: the modules made with "zpipe -3" are of method 5
2026-12  the option IS the method (-5 for the SFX modules), the errors of the
         input and of the output are looked at, nothing else is left

To compress or decompress:   zpipe -option < input > output

Options are:
  -1 ... -5  compress with this method of libzpaq (5 is the smallest)
  -d         decompress

It is only used to compress the SFX modules of zpaqfranz: see SFX.md.
With method 5 the output depends on the input only (not on the compiler,
the date, the CPU or the number of cores).

To compile: see build.bat
*/

#include <stdio.h>
#include <stdlib.h>
#ifndef unix
#include <fcntl.h> // for setmode(), requires g++
#include <io.h>
#endif

// libzpaq requires error() and concrete derivations of Reader and Writer
namespace libzpaq {
  void error(const char* msg) {
    fprintf(stderr, "zpipe error: %s\n", msg);
    exit(1);
  }
}
#include "libzpaq.h"

struct File: public libzpaq::Reader, public libzpaq::Writer {
  FILE* f;
  File(FILE* f_): f(f_) {}
  int get() {return getc(f);}
  void put(int c) {putc(c, f);}
};

// Print help message and exit
void usage() {
  fprintf(stderr,
    "zpipe 2.01 file compressor (modified for zpaqfranz)\n"
    "(C) 2010, Dell Inc.\n"
    "Licensed under GPL v3. See http://www.gnu.org/copyleft/gpl.html\n"
    "\n"
    "Usage: zpipe -option < input > output\n"
    "Options are:\n"
    "  -1 ... -5  compress with this method (5 is the smallest)\n"
    "  -d         decompress\n");
  exit(1);
}

int main(int argc, char** argv) {

  // In Windows, put stdin and stdout in binary mode
#ifndef unix
  setmode(0, O_BINARY);  // stdin in binary mode
  setmode(1, O_BINARY);  // stdout in binary mode
#endif
  File in(stdin);
  File out(stdout);

  if (argc!=2 || argv[1][0]!='-' || argv[1][1]==0 || argv[1][2]!=0)
    usage();
  const char option=argv[1][1];

  if (option=='d')
    libzpaq::decompress(&in, &out);
  else if (option>='1' && option<='5') {
    const char method[2]={option, 0};
    libzpaq::compress(&in, &out, method);
  }
  else
    usage();

  if (ferror(stdin))
    libzpaq::error("cannot read the input");
  if (fflush(stdout)!=0 || ferror(stdout))
    libzpaq::error("cannot write the output");
  return 0;
}
