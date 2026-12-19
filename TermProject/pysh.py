import argparse
from persistent import PersistentShell

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--image', default='disk.img')

    PersistentShell(parser.parse_args().image).run()
