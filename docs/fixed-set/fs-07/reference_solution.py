def parse(lines):
    out = {}
    for line in lines:
        if line.count('=') != 1:
            continue
        name, value = line.split('=')
        out[name] = value
    return out
