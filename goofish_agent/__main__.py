"""python -m goofish_agent —— 与 console_script 等价。"""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
