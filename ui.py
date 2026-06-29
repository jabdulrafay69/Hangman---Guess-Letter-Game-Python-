import pygame
import sys
import os
import random
import ctypes
import ctypes.wintypes
import time

pygame.init()
pygame.mixer.init()

# =========================================
#  WINDOW (Reduced size)
# =========================================
WIDTH, HEIGHT = 800, 450
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Hangman – UI Mirror")
clock = pygame.time.Clock()

# =========================================
#  PATHS
# =========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def load_img(name):
    return pygame.image.load(os.path.join(BASE_DIR, name))

def load_snd(name):
    return pygame.mixer.Sound(os.path.join(BASE_DIR, name))

# =========================================
#  IMAGES & SOUNDS
# =========================================
bg_main_menu = load_img("Image.jpeg")
bg_rules     = load_img("Image2.jpeg")
bg_category  = load_img("Image3.jpeg")
bg_game      = load_img("Image4.jpeg")
bg1 = bg2 = bg3 = bg4 = None

def scale_backgrounds(w, h):
    global bg1, bg2, bg3, bg4
    bg1 = pygame.transform.scale(bg_main_menu, (w, h))
    bg2 = pygame.transform.scale(bg_rules,     (w, h))
    bg3 = pygame.transform.scale(bg_category,  (w, h))
    bg4 = pygame.transform.scale(bg_game,      (w, h))

scale_backgrounds(WIDTH, HEIGHT)

enter_sound = load_snd("Enter.mp3")
exit_sound  = load_snd("Exit.mp3")

# =========================================
#  FONTS & COLOURS (Proportionally sized down)
# =========================================
font        = pygame.font.SysFont("impact", 28)
small_font  = pygame.font.SysFont("impact", 20)
big_font    = pygame.font.SysFont("impact", 60)
hint_font   = pygame.font.SysFont("impact", 16)
letter_font = pygame.font.SysFont("impact", 48)

WHITE  = (255, 255, 255)
BLACK  = (0,   0,   0  )
RED    = (220, 40,  40 )
YELLOW = (255, 230, 50 )
GREEN  = (50,  210, 80 )
ORANGE = (255, 160, 30 )
GRAY   = (160, 160, 160)

# ---- Windows API keypress injection ----
user32 = ctypes.windll.user32

def find_dosbox_window():
    result = []
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool,
                                         ctypes.wintypes.HWND,
                                         ctypes.wintypes.LPARAM)
    def callback(hwnd, lParam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.upper()
            if "DOSBOX" in title or "HANGMAN" in title:
                result.append(hwnd)
        return True
    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return result[0] if result else None

VK_MAP = {**{chr(65+i): 0x41+i for i in range(26)},
          '1':0x31,'2':0x32,'3':0x33,'4':0x34,
          '\r':0x0D,'Y':0x59,'N':0x4E}
WM_KEYDOWN = 0x0100
WM_KEYUP   = 0x0101

def send_key_to_dosbox(ch):
    hwnd = find_dosbox_window()
    if not hwnd:
        return
    ch  = ch.upper()
    vk  = VK_MAP.get(ch)
    if vk is None:
        return
    user32.PostMessageW(hwnd, WM_KEYDOWN, vk, 1 | (vk << 16))
    time.sleep(0.05)
    user32.PostMessageW(hwnd, WM_KEYUP,   vk, 1 | (vk << 16) | 0xC0000000)

# ---- Word lists (exact copy from ASM) ----
WORDS = {
    1: ['PIZZA','PASTA','BREAD','APPLE','MANGO','STEAK','SUSHI','ONION','CHIPS','GRAPE'],
    2: ['TIGER','ZEBRA','WHALE','SHARK','PANDA','HORSE','KOALA','SNAKE','EAGLE','CAMEL'],
    3: ['PARIS','TOKYO','ITALY','SPAIN','CHINA','DUBAI','EGYPT','TEXAS','MIAMI','SEOUL'],
    4: ['PHONE','WATCH','TABLE','CHAIR','KNIFE','CLOCK','GLASS','PAPER','LIGHT','RADIO'],
}
CAT_NAMES = {1:'FOOD', 2:'ANIMAL', 3:'PLACE', 4:'THING'}

# ---- Game state ----
state        = "menu"
category_id  = 0
target_word  = ""
word_display = []
lives        = 6
guessed      = set()
status_msg   = ""
status_color = WHITE
status_timer = 0

def reset_game():
    global lives, guessed, word_display, target_word, status_msg, status_timer
    lives        = 6
    guessed      = set()
    status_msg   = ""
    status_timer = 0
    idx          = random.randint(0, 9)
    target_word  = WORDS[category_id][idx]
    word_display = ['_'] * 5

def guess_letter(ch):
    global lives, state
    ch = ch.upper()
    if ch in guessed:
        return 'already'
    guessed.add(ch)
    if ch in target_word:
        for i, c in enumerate(target_word):
            if c == ch:
                word_display[i] = ch
        if '_' not in word_display:
            state = 'win'
        return 'correct'
    else:
        lives -= 1
        if lives <= 0:
            state = 'lose'
        return 'wrong'

# ---- Buttons ----
class Button:
    def __init__(self, text, x, y, w, h):
        self.text = text
        self.rect = pygame.Rect(x, y, w, h)
    def draw(self):
        mouse  = pygame.mouse.get_pos()
        shadow = self.rect.copy(); shadow.x += 3; shadow.y += 3
        pygame.draw.rect(screen, BLACK, shadow, border_radius=8)
        color  = (160,100,40) if self.rect.collidepoint(mouse) else (90,60,20)
        pygame.draw.rect(screen, color, self.rect, border_radius=8)
        pygame.draw.rect(screen, (220,180,80), self.rect, 2, border_radius=8)
        txt = font.render(self.text, True, WHITE)
        screen.blit(txt,(self.rect.centerx-txt.get_width()//2,
                         self.rect.centery-txt.get_height()//2))
    def clicked(self, event):
        # Changed to MOUSEBUTTONUP to prevent click bleeding into other frames
        return event.type == pygame.MOUSEBUTTONUP and self.rect.collidepoint(event.pos)

class CatButton:
    def __init__(self, num, label):
        self.num=num; self.label=label
        self.rect=pygame.Rect(0,0,180,45); self.selected=False
    def draw(self):
        mouse=pygame.mouse.get_pos(); hover=self.rect.collidepoint(mouse)
        shadow=self.rect.copy(); shadow.x+=3; shadow.y+=3
        pygame.draw.rect(screen,BLACK,shadow,border_radius=8)
        if self.selected:   color,border=(40,160,80),(100,255,140)
        elif hover:         color,border=(160,100,40),(220,180,80)
        else:               color,border=(50,50,110),(100,120,210)
        pygame.draw.rect(screen,color,self.rect,border_radius=8)
        pygame.draw.rect(screen,border,self.rect,2,border_radius=8)
        txt=font.render(f"{self.num}. {self.label}",True,WHITE)
        screen.blit(txt,(self.rect.centerx-txt.get_width()//2,
                         self.rect.centery-txt.get_height()//2))
    def clicked(self,event):
        return event.type==pygame.MOUSEBUTTONUP and self.rect.collidepoint(event.pos)

play_btn       = Button("PLAY",       0,0,180,50)
rules_btn      = Button("RULES",      0,0,180,50)
exit_btn       = Button("EXIT",       0,0,180,50)
back_btn_rules = Button("BACK",       0,0,120,40)
back_btn_cat   = Button("BACK",       0,0,120,40)
quit_game_btn  = Button("QUIT",       0,0,120,40)
play_again_btn = Button("PLAY AGAIN", 0,0,180,50)
menu_btn       = Button("MAIN MENU",  0,0,180,50)
cat_buttons    = [CatButton(1,"FOOD"),CatButton(2,"ANIMAL"),
                  CatButton(3,"PLACE"),CatButton(4,"THING")]

# ---- Hangman drawing (Scaled down coordinates) ----
def draw_hangman(h, cx, cy):
    c = BLACK
    pygame.draw.line(screen,c,(cx,cy-90),(cx,cy+80),4)
    pygame.draw.line(screen,c,(cx-50,cy+80),(cx+50,cy+80),4)
    pygame.draw.line(screen,c,(cx,cy-90),(cx+60,cy-90),4)
    pygame.draw.line(screen,c,(cx+60,cy-90),(cx+60,cy-70),3)
    p = 6 - h
    if p>=1: pygame.draw.circle(screen,c,(cx+60,cy-55),16,3)
    if p>=2: pygame.draw.line(screen,c,(cx+60,cy-39),(cx+60,cy+15),3)
    if p>=3: pygame.draw.line(screen,c,(cx+60,cy-25),(cx+35,cy-5),3)
    if p>=4: pygame.draw.line(screen,c,(cx+60,cy-25),(cx+85,cy-5),3)
    if p>=5: pygame.draw.line(screen,c,(cx+60,cy+15),(cx+35,cy+50),3)
    if p>=6: pygame.draw.line(screen,c,(cx+60,cy+15),(cx+85,cy+50),3)

# ---- Game screen overlay (Repositioned elements) ----
def draw_game_screen(w, h):
    global status_timer
    panel = pygame.Surface((360,290),pygame.SRCALPHA)
    panel.fill((0,0,0,175))
    screen.blit(panel,(20,70))

    cat_name = CAT_NAMES.get(category_id,"")
    screen.blit(hint_font.render(f"CATEGORY: {cat_name}",True,YELLOW),(35,80))

    hcol = GREEN if lives>3 else ORANGE if lives>1 else RED
    screen.blit(font.render(f"LIVES : {lives}",True,hcol),(35,105))
    for i in range(6):
        col = hcol if i<lives else (70,70,70)
        pygame.draw.circle(screen,col,(40+i*24,148),8)

    screen.blit(font.render("WORD:",True,WHITE),(35,168))
    bx,by = 35,200
    for ch in word_display:
        pygame.draw.rect(screen,(60,60,60),(bx,by,44,52),border_radius=4)
        pygame.draw.rect(screen,YELLOW,   (bx,by,44,52),2,border_radius=4)
        lsurf = letter_font.render(ch,True,YELLOW if ch!='_' else (100,100,100))
        screen.blit(lsurf,(bx+22-lsurf.get_width()//2, by+26-lsurf.get_height()//2))
        bx += 52

    screen.blit(hint_font.render("GUESSED:",True,GRAY),(35,270))
    gx=115
    for letter in sorted(guessed):
        col = GREEN if letter in target_word else RED
        screen.blit(small_font.render(letter,True,col),(gx,266))
        gx+=18

    if status_msg and status_timer>0:
        status_timer-=1
        screen.blit(font.render(status_msg,True,status_color),(35,305))

    draw_hangman(lives, w-130, h//2-10)

    hwnd = find_dosbox_window()
    htxt = "DOSBox CONNECTED  |  Type letters here to play" if hwnd \
           else "DOSBox NOT FOUND  |  Open DOSBox and run hangman.exe"
    hcol2 = GREEN if hwnd else ORANGE
    hs = hint_font.render(htxt,True,hcol2)
    screen.blit(hs,(w//2-hs.get_width()//2, h-28))

def draw_end_screen(w, h):
    draw_hangman(lives, w-130, h//2-10)
    msg,color = ("YOU WIN!",GREEN) if state=="win" else ("GAME OVER!",RED)
    bx = w//2 - big_font.size(msg)[0]//2
    by = h//2 - 130
    screen.blit(big_font.render(msg,True,BLACK),(bx+3,by+3))
    screen.blit(big_font.render(msg,True,color),(bx,by))
    rev = font.render(f"WORD WAS:  {target_word}",True,WHITE)
    screen.blit(rev,(w//2-rev.get_width()//2, by+75))
    play_again_btn.rect.topleft=(w//2-200, by+135)
    menu_btn.rect.topleft      =(w//2+20,  by+135)
    play_again_btn.draw(); menu_btn.draw()
    hs = hint_font.render("Y = Play Again     N = Main Menu",True,GRAY)
    screen.blit(hs,(w//2-hs.get_width()//2, by+195))

# ---- Main loop ----
running=True; selected_cat=0

while running:
    WIDTH,HEIGHT = screen.get_size()

    play_btn.rect.topleft       = (WIDTH//2-90, HEIGHT//2-40)
    rules_btn.rect.topleft      = (WIDTH//2-90, HEIGHT//2+20)
    exit_btn.rect.topleft       = (WIDTH//2-90, HEIGHT//2+80)
    back_btn_rules.rect.topleft = (20,20)
    back_btn_cat.rect.topleft   = (20,20)
    quit_game_btn.rect.topleft  = (WIDTH-140,20)

    positions = [(WIDTH//2-195,HEIGHT//2-40),(WIDTH//2+15,HEIGHT//2-40),
                 (WIDTH//2-195,HEIGHT//2+20),(WIDTH//2+15,HEIGHT//2+20)]
    for i,cb in enumerate(cat_buttons):
        cb.rect.topleft=positions[i]; cb.selected=(cb.num==selected_cat)

    for event in pygame.event.get():
        if event.type==pygame.QUIT:
            running=False
        elif event.type==pygame.VIDEORESIZE:
            scale_backgrounds(event.w,event.h)

        if state=="menu":
            if play_btn.clicked(event):
                enter_sound.play(); send_key_to_dosbox('1')
                selected_cat=0; state="category"
            elif rules_btn.clicked(event):
                enter_sound.play(); send_key_to_dosbox('2'); state="rules"
            elif exit_btn.clicked(event):
                exit_sound.play(); send_key_to_dosbox('3')
                pygame.time.delay(300); running=False

        elif state=="rules":
            if back_btn_rules.clicked(event):
                exit_sound.play(); send_key_to_dosbox('\r'); state="menu"
                  

        elif state=="category":
            if back_btn_cat.clicked(event):
                exit_sound.play(); state="menu"
            for cb in cat_buttons:
                if cb.clicked(event):
                    enter_sound.play(); selected_cat=cb.num
                    category_id=cb.num; send_key_to_dosbox(str(cb.num))
                    reset_game(); state="game"
            if event.type==pygame.KEYDOWN:
                km={pygame.K_1:1,pygame.K_2:2,pygame.K_3:3,pygame.K_4:4}
                if event.key in km:
                    enter_sound.play(); category_id=km[event.key]
                    selected_cat=category_id
                    send_key_to_dosbox(str(category_id))
                    reset_game(); state="game"

        elif state=="game":
            if quit_game_btn.clicked(event):
                exit_sound.play(); send_key_to_dosbox('N'); state="menu"
            if event.type==pygame.KEYDOWN and event.unicode.isalpha():
                ch=event.unicode.upper()
                send_key_to_dosbox(ch)
                result=guess_letter(ch)
                if result=='correct':
                    enter_sound.play()
                    status_msg=f"CORRECT!  '{ch}' is in the word"
                    status_color=GREEN; status_timer=120
                elif result=='wrong':
                    exit_sound.play()
                    status_msg=f"WRONG!  '{ch}' is not in the word"
                    status_color=RED; status_timer=120
                else:
                    status_msg=f"ALREADY GUESSED '{ch}'!"
                    status_color=YELLOW; status_timer=120

        elif state in ("win","lose"):
            if quit_game_btn.clicked(event):
                exit_sound.play(); send_key_to_dosbox('N'); state="menu"
            if play_again_btn.clicked(event):
                enter_sound.play(); send_key_to_dosbox('Y')
                reset_game(); state="game"
            if menu_btn.clicked(event):
                exit_sound.play(); send_key_to_dosbox('N'); state="menu"
            if event.type==pygame.KEYDOWN:
                if event.key==pygame.K_y:
                    enter_sound.play(); send_key_to_dosbox('Y')
                    reset_game(); state="game"
                elif event.key==pygame.K_n:
                    exit_sound.play(); send_key_to_dosbox('N'); state="menu"

    # ---- Draw ----
    if state=="menu":
        screen.blit(bg1,(0,0))
        play_btn.draw(); rules_btn.draw(); exit_btn.draw()
        hwnd=find_dosbox_window()
        dtxt = "DOSBox: CONNECTED" if hwnd else "DOSBox: NOT FOUND — open DOSBox and run hangman.exe"
        dcol = GREEN if hwnd else RED
        screen.blit(hint_font.render(dtxt,True,dcol),(15,HEIGHT-24))

    elif state=="rules":
        screen.blit(bg2,(0,0)); back_btn_rules.draw()
        panel=pygame.Surface((560,220),pygame.SRCALPHA); panel.fill((0,0,0,175))
        screen.blit(panel,(WIDTH//2-280,HEIGHT//2-90))
        lines=[("HOW TO PLAY",YELLOW,font),
               ("Pick a category  ( 1 / 2 / 3 / 4 )",WHITE,small_font),
               ("Guess the 5-letter word one letter at a time",WHITE,small_font),
               ("6 lives — each wrong guess costs one",WHITE,small_font),
               ("Type letters in THIS window to play",WHITE,small_font),
               ("",WHITE,small_font),
               ("Press any key or BACK to return",GRAY,hint_font)]
        for i,(line,col,fnt) in enumerate(lines):
            s=fnt.render(line,True,col)
            screen.blit(s,(WIDTH//2-s.get_width()//2, HEIGHT//2-80+i*28))

    elif state=="category":
        screen.blit(bg3,(0,0)); back_btn_cat.draw()
        panel=pygame.Surface((400,45),pygame.SRCALPHA); panel.fill((0,0,0,160))
        screen.blit(panel,(WIDTH//2-200,HEIGHT//2-95))
        title=font.render("SELECT A CATEGORY",True,YELLOW)
        screen.blit(title,(WIDTH//2-title.get_width()//2, HEIGHT//2-88))
        for cb in cat_buttons: cb.draw()
        hs=hint_font.render("Click a button  OR  press  1 / 2 / 3 / 4",True,GRAY)
        screen.blit(hs,(WIDTH//2-hs.get_width()//2, HEIGHT//2+85))

    elif state=="game":
        screen.blit(bg4,(0,0)); draw_game_screen(WIDTH,HEIGHT); quit_game_btn.draw()

    elif state in ("win","lose"):
        screen.blit(bg4,(0,0)); draw_end_screen(WIDTH,HEIGHT); quit_game_btn.draw()

    pygame.display.flip()
    clock.tick(60)

pygame.quit()
sys.exit()