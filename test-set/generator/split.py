"""Which customers and items belong to the practice set and which to the exam.

The two halves never touch. Near twins (zinc and stainless, 20 and 30 mm, corded and uncorded)
exist inside both halves, and the full catalogue is always on the shelf when a line is matched.
"""
from __future__ import annotations

DEV_CUSTOMERS = ["C0001", "C0002", "C0003", "C0004", "C0005", "C0007", "C0009", "C0012",
                 "C0013", "C0020", "C0022"]
EXAM_CUSTOMERS = ["C0006", "C0008", "C0010", "C0011", "C0014", "C0015", "C0016", "C0017",
                  "C0018", "C0019", "C0021", "C0023", "C0024", "C0025"]

_DEV_NUMBERS = """
1-3 7-10 14-16 18 19 23-26 29 30 33 35 37 39-41 46 47 54 55 58 65-67 72 73 75 80 81 84 85
90 93 95 96 100 101 104 108 109 115-117 121 122 126-128 132-135 138-140 145 146 149-151 157-159
161-163 165-168 170 176 177 179 183 184 189-193 200 206 207 210-213 222 223 229 233 234 238 239
241 242 248-251 254-256 262-265 268 269 274 276-278 287-289 292 293 297 299
"""


def _expand(text: str) -> set[int]:
    out: set[int] = set()
    for part in text.split():
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


DEV_ITEMS = frozenset(f"IT-{10000 + n}" for n in _expand(_DEV_NUMBERS))
EXAM_ITEMS = frozenset(f"IT-{10000 + n}" for n in range(1, 301)) - DEV_ITEMS

# items that exam 1 used as an answer (its two runs are finished); exam 2 takes the others first
EXAM1_ITEMS = frozenset(f"IT-{10000 + n}" for n in _expand("""
4-6 11-13 17 21-22 27-28 31-32 34 38 43 45 48 51-52 56-57 59 61-62 71 74 76-79 82-83 86-88
91-92 94 103 105-106 110 112-114 118 120 123-125 129 131 136-137 141-143 147-148 153-156 160
171 174 178 180-182 185-187 194-195 198-199 201-204 208-209 215-218 220-221 224 226-228 230-232
235 237 240 243-245 252-253 258-261 266 270-273 275 279-285 290-291 295-296 298
"""))
