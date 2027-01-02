def parse(lines):
    return {line.split('=')[0]: line.split('=')[1] for line in lines}
