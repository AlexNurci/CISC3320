HW6 - Toy File System

Design

The disk is a 65,536-byte bytearray with 256 blocks of 256 bytes.

Superblock: block 0. Bitmaps: blocks 1–2. Inodes: blocks 3–18. Data: blocks 19–255.

There are 64 inodes, each with 10 direct pointers and one indirect pointer.

Directory entries contain a 28-byte name and a 4-byte inode number.

First-fit allocation selects the lowest available inode or block.

Maximum file size: 18,944 bytes.

Failed operations leave the disk unchanged.

Directories grow as needed and retain their blocks until deleted.

Saving and loading preserve the entire disk image.

Usage

Run: python3 toyfs.py

Commands:

mkdir /path

ls /path

write /path text

cat /path

rm /path

stat /path

fsstat

save

load

exit

Only absolute paths are supported. The disk image is saved on exit and loaded on restart.

Test: python3 -B test_toyfs.py
