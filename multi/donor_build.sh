#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../infiniswap_daemon"
# Match the fork's IPv4-only portal parser. Reject invalid addresses.
sed -i '18,32{s/sockaddr_in6/sockaddr_in/g;s/sin6_/sin_/g;s/AF_INET6/AF_INET/g;};31c if (inet_pton(AF_INET, argv[1], \&addr.sin_addr) != 1) return 2;' infiniswap-daemon.c
bash autogen.sh
./configure
make -j4
