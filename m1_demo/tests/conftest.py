import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from card_pool import generate_baqian_pool

CARDS = generate_baqian_pool(seed=42)  # 复用，seed 与生产一致
