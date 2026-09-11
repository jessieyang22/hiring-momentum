"""Retrieve real Yahoo/SEC/Indeed observations; no generated fallback."""
import argparse
from real_research.download import download
if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['real'],default='real')
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    download(refresh=args.refresh)
