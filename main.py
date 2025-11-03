# black_55/main.py
import pygame, sys, os, re, glob, random

# --------------------------------
# Window / Layout
# --------------------------------
WIDTH, HEIGHT = 820, 480
FPS = 60

# 配色（フェルト＋木枠）
FELT_BASE   = (18, 90, 50)
FELT_DARK   = (14, 70, 40)
FELT_LIGHT  = (28, 120, 68)
WOOD_DARK   = (70, 45, 20)
WOOD_EDGE   = (100, 70, 35)

CARD_W, CARD_H = 80, 112
GAP = 14

DEALER_Y = 46
PLAYER_Y = HEIGHT - CARD_H - 52
CENTER_X = WIDTH // 2

ST_TITLE = 0
ST_DEAL  = 1
ST_PLAYER= 2
ST_DEALER= 3
ST_RESULT= 4

DEAL_EVENT = pygame.USEREVENT + 1
DEAL_SPEED_MS = 220

# --------------------------------
# Cards: index & loading
# --------------------------------
SUITS = [("S","spades"), ("H","hearts"), ("D","diamonds"), ("C","clubs")]
RANKS = ["A"] + [str(i) for i in range(2,11)] + ["J","Q","K"]

rank_map = {"a":"A","j":"J","q":"Q","k":"K","t":"10","10":"10", **{str(i):str(i) for i in range(2,10)}}
suit_map = {"s":"spades","spade":"spades","spades":"spades",
            "h":"hearts","heart":"hearts","hearts":"hearts",
            "d":"diamonds","diamond":"diamonds","diamonds":"diamonds",
            "c":"clubs","club":"clubs","clubs":"clubs"}

pat_suit_rank = re.compile(r"^(clubs|hearts|diamonds|spades)_([0-9]+|[ajqkt])\.(png|jpg|jpeg)$", re.I)
pat_rank_suit = re.compile(r"^([0-9]+|[ajqkt])([shdc])\.(png|jpg|jpeg)$", re.I)
pat_rank_of   = re.compile(r"^([0-9]+|[ajqkt])_of_(spades|hearts|diamonds|clubs)\.(png|jpg|jpeg)$", re.I)

def normalize_rank(t): return rank_map.get(t.lower())
def normalize_suit(t): return suit_map.get(t.lower())

def guess_cards_dir(script_dir):
    cand = [os.path.join(script_dir, "cards")]
    parent = os.path.abspath(os.path.join(script_dir, os.pardir))
    try:
        for name in os.listdir(parent):
            p = os.path.join(parent, name)
            if os.path.isdir(p):
                cand.append(p); cand.append(os.path.join(p, "cards"))
    except Exception:
        pass
    for c in cand:
        if os.path.isdir(c):
            files = [f.lower() for f in os.listdir(c)]
            if any(any(sig in f for sig in ("clubs_","hearts_","diamonds_","spades_","_of_")) for f in files):
                return c
    return cand[0]

def build_card_index(cards_dir):
    index = {}
    if not os.path.isdir(cards_dir): return index
    for path in glob.glob(os.path.join(cards_dir, "*")):
        name = os.path.basename(path)
        m = pat_suit_rank.match(name)
        if m:
            s = normalize_suit(m.group(1)); r = normalize_rank(m.group(2))
            if s and r: index[(s,r)] = path; continue
        m = pat_rank_suit.match(name)
        if m:
            r = normalize_rank(m.group(1)); s = normalize_suit(m.group(2))
            if s and r: index[(s,r)] = path; continue
        m = pat_rank_of.match(name)
        if m:
            r = normalize_rank(m.group(1)); s = normalize_suit(m.group(2))
            if s and r: index[(s,r)] = path; continue
    return index

def load_scaled(path):
    img = pygame.image.load(path).convert_alpha()
    w,h = img.get_size()
    s = min(CARD_W/w, CARD_H/h)
    return pygame.transform.smoothscale(img, (max(1,int(w*s)), max(1,int(h*s))))

def find_cardback(cards_dir):
    for name in ["back_dark.png","back_light.png","back.png"]:
        p = os.path.join(cards_dir, name)
        if os.path.exists(p):
            return load_scaled(p)
    surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
    pygame.draw.rect(surf, (20,40,70), (0,0,CARD_W,CARD_H), border_radius=8)
    pygame.draw.rect(surf, (230,230,240), (4,4,CARD_W-8,CARD_H-8), width=2, border_radius=6)
    return surf

# --------------------------------
# Blackjack logic
# --------------------------------
def make_deck():
    return [(suit_full, rank) for _,suit_full in SUITS for rank in RANKS]

def hand_value(cards):
    total, aces = 0, 0
    for _, r in cards:
        if r in ["J","Q","K"]: total += 10
        elif r == "A": total += 11; aces += 1
        else: total += int(r)
    while total > 21 and aces:
        total -= 10; aces -= 1
    return total

def is_blackjack(cards):
    return len(cards) == 2 and hand_value(cards) == 21

# --------------------------------
# Background (高級感仕上げ)
# --------------------------------
def make_bg_surface(w, h):
    surf = pygame.Surface((w, h)).convert_alpha()

    # 木枠（外周）
    pygame.draw.rect(surf, WOOD_DARK, (0,0,w,h))
    pygame.draw.rect(surf, WOOD_EDGE, (6,6,w-12,h-12), border_radius=16)
    # テーブル面（内側フェルト領域）
    table = pygame.Rect(14,14,w-28,h-28)
    pygame.draw.rect(surf, FELT_BASE, table, border_radius=16)

    # フェルトの微グラデーション
    felt = pygame.Surface((table.w, table.h), pygame.SRCALPHA)
    felt.fill(FELT_BASE)
    grad = pygame.Surface((table.w, table.h), pygame.SRCALPHA)
    for i in range(table.h):
        a = int(60 * (i / table.h))
        pygame.draw.line(grad, (*FELT_LIGHT, a//6), (0,i), (table.w, i))
    felt.blit(grad, (0,0), special_flags=pygame.BLEND_RGBA_ADD)

    # ダイヤ模様
    pat = pygame.Surface((table.w, table.h), pygame.SRCALPHA)
    step = 46
    for y in range(step//2, table.h, step):
        for x in range(step//2, table.w, step):
            pygame.draw.polygon(pat, FELT_DARK,
                                [(x, y-3),(x+3,y),(x,y+3),(x-3,y)])
    felt.blit(pat, (0,0), special_flags=pygame.BLEND_RGBA_MULT)

    # ビネット（周辺を暗く）
    vign = pygame.Surface((table.w, table.h), pygame.SRCALPHA)
    for i in range(18):
        r = 8 + i*2
        alpha = max(0, 80 - i*4)
        pygame.draw.rect(vign, (0,0,0,alpha), (0,0,table.w,table.h), width=r, border_radius=16)
    felt.blit(vign, (0,0), special_flags=pygame.BLEND_RGBA_SUB)

    # ほんのりハイライト（上側）
    hl = pygame.Surface((table.w, table.h//3), pygame.SRCALPHA)
    pygame.draw.rect(hl, (255,255,255,18), hl.get_rect(), border_radius=12)
    felt.blit(hl, (0,0), special_flags=pygame.BLEND_RGBA_ADD)

    surf.blit(felt, table.topleft)
    return surf

def draw_card_shadow(screen, x, y):
    sh = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)
    pygame.draw.rect(sh, (0,0,0,70), (6,8,CARD_W-8,CARD_H-8), border_radius=8)
    screen.blit(sh, (x, y))

# --------------------------------
# Draw helpers
# --------------------------------
def draw_hand(screen, imgs, hand, x_center, y, hide_first=False):
    x = x_center - (len(hand)*(CARD_W+GAP)-GAP)//2
    for i,(s,r) in enumerate(hand):
        draw_card_shadow(screen, x, y)
        if hide_first and i == 1:
            screen.blit(imgs["back"], (x, y))
        else:
            screen.blit(imgs[(s,r)], (x, y))
        x += CARD_W + GAP

def draw_text_center(screen, font, text, y, color=(240,245,240)):
    s = font.render(text, True, color)
    screen.blit(s, (CENTER_X - s.get_width()//2, y))

# --------------------------------
# Main
# --------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Blackjack")
    clock = pygame.time.Clock()
    font  = pygame.font.SysFont(None, 22)
    big   = pygame.font.SysFont(None, 36)
    small = pygame.font.SysFont(None, 16)

    bg = make_bg_surface(WIDTH, HEIGHT)

    # images
    script_dir = os.path.dirname(__file__)
    cards_dir  = guess_cards_dir(script_dir)
    index = build_card_index(cards_dir)
    imgs = {"back": find_cardback(cards_dir)}
    for k, p in index.items():
        imgs[k] = load_scaled(p)

    # game state
    state = ST_TITLE
    deck = []
    player = []
    dealer = []
    deal_queue = []
    result_text = ""

    def start_game():
        nonlocal state, deck, player, dealer, result_text, deal_queue
        deck = make_deck()
        random.shuffle(deck)
        player, dealer = [], []
        result_text = ""
        deal_queue = ["P","D","P","D"]
        state = ST_DEAL
        pygame.time.set_timer(DEAL_EVENT, DEAL_SPEED_MS)

    def finish_result(text):
        nonlocal state, result_text
        result_text = text
        state = ST_RESULT
        pygame.time.set_timer(DEAL_EVENT, 0)

    running = True
    while running:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE: running = False
                if state in (ST_TITLE, ST_RESULT) and e.key == pygame.K_SPACE:
                    start_game()
                if state == ST_PLAYER:
                    if e.key == pygame.K_h:
                        if deck:
                            player.append(deck.pop())
                            if hand_value(player) > 21:
                                finish_result("Player Bust! Dealer Wins")
                    elif e.key == pygame.K_s:
                        state = ST_DEALER
                if e.key == pygame.K_r:
                    start_game()
            elif e.type == DEAL_EVENT and state == ST_DEAL:
                if deal_queue:
                    who = deal_queue.pop(0)
                    if who == "P": player.append(deck.pop())
                    else:          dealer.append(deck.pop())
                else:
                    pygame.time.set_timer(DEAL_EVENT, 0)
                    if is_blackjack(player) and is_blackjack(dealer):
                        finish_result("Push (Both Blackjack)")
                    elif is_blackjack(player):
                        finish_result("Blackjack! Player Wins")
                    elif is_blackjack(dealer):
                        finish_result("Dealer Blackjack")
                    else:
                        state = ST_PLAYER

        if state == ST_DEALER:
            pygame.time.wait(300)
            if hand_value(dealer) < 17:
                dealer.append(deck.pop())
                if hand_value(dealer) > 21:
                    finish_result("Dealer Bust! Player Wins")
            else:
                pv, dv = hand_value(player), hand_value(dealer)
                if pv > dv: finish_result("Player Wins")
                elif pv < dv: finish_result("Dealer Wins")
                else: finish_result("Push")

        # ---- draw ----
        screen.blit(bg, (0,0))

        # タイトルはタイトル画面のときだけ
        if state == ST_TITLE:
            draw_text_center(screen, big, "BLACKJACK", 22)

        draw_text_center(screen, small,
                         "SPACE: Start  |  H: Hit  S: Stand  R: Retry  Esc: Quit",
                         HEIGHT-22, (225,235,225))

        hide_hole = (state in (ST_DEAL, ST_PLAYER))
        draw_text_center(screen, small,
                         f"Dealer: {'?' if hide_hole and len(dealer)>=2 else hand_value(dealer)}",
                         DEALER_Y-20)
        draw_hand(screen, imgs, dealer, CENTER_X, DEALER_Y, hide_first=hide_hole)

        draw_text_center(screen, small, f"Player: {hand_value(player)}", PLAYER_Y + CARD_H + 6)
        draw_hand(screen, imgs, player, CENTER_X, PLAYER_Y)

        if state == ST_TITLE:
            draw_text_center(screen, font, "Press SPACE to deal", HEIGHT//2 - 8)
        elif state == ST_PLAYER:
            draw_text_center(screen, font, "Your turn: H=Hit / S=Stand", HEIGHT//2 - 8)
        elif state == ST_DEALER:
            draw_text_center(screen, font, "Dealer's turn...", HEIGHT//2 - 8)
        elif state == ST_RESULT:
            draw_text_center(screen, big, result_text, HEIGHT//2 - 14)
            draw_text_center(screen, font, "SPACE or R to play again", HEIGHT//2 + 22)

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit(); sys.exit()

if __name__ == "__main__":
    main()
