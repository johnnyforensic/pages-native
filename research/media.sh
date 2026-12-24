#!/bin/sh
# SPDX-License-Identifier: MPL-2.0
# From the project root, generate fresh fixtures in an unused directory.
set -eu
umask 077
out="$1"
case "$out" in /*|*..*|-*|*'.pages'*|*'.template'*) exit 2;; esac
mkdir "$out"
xcrun swift -O research/moon.swift | ffmpeg -v error -nostdin -n \
  -f rawvideo -pixel_format rgb24 -video_size 640x360 -framerate 24 -i pipe:0 \
  -an -c:v libx264 -pix_fmt yuv420p -crf 17 -threads 2 -movflags +faststart "$out/Lunation.mp4"
ffmpeg -v error -nostdin -n -f lavfi \
  -i "aevalsrc=0.08*(sin(2*PI*392*t)+0.6*sin(2*PI*587.33*t)+0.3*sin(2*PI*784*t))*exp(-1.4*t)*(1-exp(-80*t)):s=44100:d=4" \
  -ac 1 -c:a aac -b:a 96k -movflags +faststart "$out/Gate.m4a"
ffmpeg -v error -nostdin -n -i "$out/Lunation.mp4" -i "$out/Gate.m4a" -map 0:v -map 1:a -c copy -movflags +faststart "$out/Duet.mp4"
ffmpeg -nostdin -v error -n -f lavfi \
  -i "aevalsrc=0.08*(sin(2*PI*330*t)+0.6*sin(2*PI*494*t)+0.3*sin(2*PI*660*t))*exp(-1.4*t)*(1-exp(-80*t)):s=44100:d=4" \
  -ac 1 -c:a aac -b:a 96k -movflags +faststart "$out/Echo.m4a"
ffmpeg -nostdin -v error -n -i "$out/Lunation.mp4" -i "$out/Echo.m4a" -map 0:v -map 1:a \
  -vf hflip -c:v libx264 -crf 17 -threads 2 -c:a copy -movflags +faststart "$out/Mirror.mp4"
for f in "$out/Lunation.mp4" "$out/Gate.m4a" "$out/Duet.mp4" "$out/Mirror.mp4" "$out/Echo.m4a"; do
  ffprobe -v error -show_entries stream=codec_name,width,height,channels,duration,nb_frames "$f"
done

