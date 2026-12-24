"""Candidate policy only. A flag requests review, never a penalty."""
import re

DIGITS = {v:k for k,v in enumerate("零一二三四五六七八九")}
DIGITS['两'] = 2
UNITS = {'十':10,'百':100,'千':1000}
COUNT = re.compile(r'([零一二两三四五六七八九十百千万0-9]+)(趟|次|元|人)')
OPPOSITES = [('开放','取消'), ('照常','推迟|取消'), ('宣布','不再'), ('恢复','暂停')]
SCOPE = ('全区|全市|全城|所有|每位|人人|即可', '暂停|仅限|需要|持.{1,8}可|须')

def number(text):
    if text.isdecimal():
        return int(text)
    if text.endswith('万') and text!='万':
        return number(text[:-1])*10000
    if not any(ch in UNITS for ch in text):
        return int(''.join(str(DIGITS[ch]) for ch in text))
    total = 0
    last = None
    for ch in text:
        if ch in UNITS:
            total += (1 if last is None else last)*UNITS[ch]
            last = None
        else:
            last = DIGITS[ch]
    return total+(last or 0)

def amounts(text):
    values = {}
    for raw,unit in COUNT.findall(text):
        try:
            value = number(raw)
        except (ValueError,KeyError):
            continue
        values.setdefault(unit,set()).add(value)
    return values

def reasons(title,body):
    a,b = amounts(title),amounts(body)
    flags = []
    if any(not a[u].issubset(b[u]) for u in a.keys() & b.keys()):
        flags.append('同单位数量缺失')
    if re.search(SCOPE[0],title) and re.search(SCOPE[1],body):
        flags.append('疑似遗漏适用条件')
    if any(t in title and re.search(p,body) for t,p in OPPOSITES):
        flags.append('疑似状态反转')
    return flags
