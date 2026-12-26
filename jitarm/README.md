In this folder I'll put a "kit" for whoever wants to help testing the JITARM, in particular for accelerating -m3 -m4 and -m5 on Apple Silicon, via the -jitarm switch
(from 66.8+)

You can manually run with ease: just add (and test) with and without -jitarm (on hot cache)


Test is important, because the extraction use (about) the very same algo.

Short version:
```
xcode-select --install
clang++ -O3 -std=c++11 -Dunix -DNOJIT -Wall zpaqfranz.cpp -o zpaqfranz -pthread
```
