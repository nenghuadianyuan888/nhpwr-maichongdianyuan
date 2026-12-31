# -*- coding: utf-8 -*-
"""图片瘦身：b/hero 的 jpg 转 webp（build.py 的 asset() 自动优先同名 .webp），微信二维码 png 压缩。

用法：python3 optimize_assets.py [assets_dir]
幂等：已存在同名 .webp 时跳过。
"""
import os
import sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'assets')


def to_webp(src, dst, quality=82):
    im = Image.open(src).convert('RGB')
    im.save(dst, 'WEBP', quality=quality, method=6)


def main():
    changed = 0
    for sub in ('img/b', 'img/hero'):
        d = os.path.join(ASSETS, sub)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith(('.jpg', '.jpeg', '.png')):
                continue
            src = os.path.join(d, fn)
            dst = os.path.splitext(src)[0] + '.webp'
            if os.path.exists(dst):
                continue
            to_webp(src, dst)
            changed += 1
            print('webp', os.path.relpath(dst, ASSETS), os.path.getsize(src), '->', os.path.getsize(dst))
    qr = os.path.join(ASSETS, 'wechat-qr.png')
    if os.path.exists(qr) and os.path.getsize(qr) > 40000:
        im = Image.open(qr).convert('RGB')
        w, h = im.size
        nw = 360
        nh = int(round(h * nw / w))
        im = im.resize((nw, nh), Image.LANCZOS).convert('P', palette=Image.ADAPTIVE, colors=16)
        tmp = qr + '.tmp.png'
        im.save(tmp, 'PNG', optimize=True)
        os.replace(tmp, qr)
        changed += 1
        print('qr', os.path.getsize(qr))
    print('done, changed=%d' % changed)


if __name__ == '__main__':
    main()
