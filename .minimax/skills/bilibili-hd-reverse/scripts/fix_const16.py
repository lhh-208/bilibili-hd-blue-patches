import re, sys
for path in sys.argv[1:]:
    txt = open(path, encoding='utf-8').read()
    n = 0
    def repl(m):
        global n
        lit = m.group(2)
        v = int(lit, 16) & 0xffffffff
        if v >= 0x80000000: v -= 0x100000000
        if -32768 <= v <= 32767:
            return m.group(0)
        n += 1
        return 'const' + m.group(1) + lit
    new = re.sub(r'const/16(\s+(?:v\d+|p\d+),\s*)(-?0x[0-9a-fA-F]+)', repl, txt)
    if new != txt:
        open(path, 'w', encoding='utf-8').write(new)
    print(path, 'upgraded', n)
