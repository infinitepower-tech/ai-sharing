#!/bin/bash
cd "$(dirname "$0")"
python3 tools/publish.py
read -n 1 -s -r -p "按任意键关闭"
