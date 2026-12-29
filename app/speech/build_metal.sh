#!/bin/sh
# Run from the repository root with Homebrew whisper.cpp installed.
set -eu
prefix=$(brew --prefix)
echo "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b  models/ggml-small.bin" | shasum -a 256 -c -
mkdir -p .local
clang++ -std=c++17 -O2 -fobjc-arc -framework Foundation -DBACKENDS=\"$prefix/opt/ggml/libexec\" \
  -I"$prefix/include" -L"$prefix/lib" app/speech/whisper.mm -lwhisper -lggml -lggml-base -o .local/whisper-metal.new
mv .local/whisper-metal.new .local/whisper-metal
