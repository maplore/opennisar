#!/usr/bin/env python3
"""Inject GA4, Google Search Console, and Bing Webmaster meta tags across all 4 OpenNISAR pages."""
import argparse, pathlib, re, subprocess

def build_snippet(ga4, gsc, bing, escaped=False):
    lines = []
    if gsc:
        lines.append(f'  <meta name="google-site-verification" content="{gsc}" />')
    if bing:
        lines.append(f'  <meta name="msvalidate.01" content="{bing}" />')
    if ga4:
        ob, cb = ('{{', '}}') if escaped else ('{', '}')
        lines.append(f'  <script async src="https://www.googletagmanager.com/gtag/js?id={ga4}"></script>')
        lines.append(f'  <script>window.dataLayer=window.dataLayer||[];function gtag(){ob}dataLayer.push(arguments);{cb}gtag("js",new Date());gtag("config","{ga4}");</script>')
    return '\n'.join(lines)

def patch_file(path, snippet):
    p = pathlib.Path(path)
    src = p.read_text()
    src = re.sub(r'\n?  <!-- ANALYTICS_START -->.*?<!-- ANALYTICS_END -->', '', src, flags=re.S)
    block = f'\n  <!-- ANALYTICS_START -->\n{snippet}\n  <!-- ANALYTICS_END -->\n</head>'
    assert '</head>' in src, f'No </head> in {path}'
    p.write_text(src.replace('</head>', block, 1))
    print(f'Wired analytics into {path}')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ga4', default='')
    ap.add_argument('--gsc', default='')
    ap.add_argument('--bing', default='')
    args = ap.parse_args()
    patch_file('/srv/studio-nisar/repo/web/index.html', build_snippet(args.ga4, args.gsc, args.bing, escaped=False))
    for gen in [
        '/srv/studio-nisar/repo/scripts/build_pulse_index.py',
        '/srv/studio-nisar/repo/scripts/build_investigative_cases.py',
        '/srv/studio-nisar/repo/scripts/build_about_writeup.py',
    ]:
        patch_file(gen, build_snippet(args.ga4, args.gsc, args.bing, escaped=True))
        subprocess.run(['python3', gen], check=True)

if __name__ == '__main__':
    main()
