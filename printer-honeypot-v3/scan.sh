#!/bin/sh
set -eu
TARGET=${1:-127.0.0.1}
nmap -sT -sV -p 80,443,515,6631,9100 "$TARGET"
sudo nmap -sU -sV -p 445 "$TARGET"
sudo nmap -sU -sV -p 161 "$TARGET"
