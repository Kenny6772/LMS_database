import streamlit as st
import random
import json
import os
import datetime
from datetime import timedelta
import hashlib
import pandas as pd
import plotly.express as px
import time
import shutil  # <--- 請新增這一行，用於自動備份

# ==============================================================================
#  0. 兼容性修復工具
# ==============================================================================
def safe_rerun():
    """自動判斷並執行正確的重新整理指令"""
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()

# ==============================================================================
#  1. 基礎設定 & 樣式
# ==============================================================================
st.set_page_config(page_title="Math DSE Master Pro",
                   page_icon="  🎓  ",
                   layout="wide")

def inject_custom_css():
    st.markdown("""
    <style>
        .stApp { background-color: #F8F9FA; }
        section[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E0E0E0; }
        /* 基礎卡片 */
        .metric-card {
            background-color: #FFFFFF; padding: 20px; border-radius: 12px;
            border: 1px solid #E0E0E0; box-shadow: 0 2px 5px rgba(0,0,0,0.05);
            margin-bottom: 15px; text-align: center;
        }
        /* 試卷題目卡片 */
        .q-header {
            background-color: #FFFFFF; padding: 15px 25px 5px 25px; border-radius: 12px 12px 0 0;
            border-left: 5px solid #4E8DF5; border-top: 1px solid #E0E0E0; border-right: 1px solid #E0E0E0;
        }
        .q-body {
            background-color: #FFFFFF; padding: 5px 25px 25px 25px; border-radius: 0 0 12px 12px;
            border-left: 5px solid #4E8DF5; border-bottom: 1px solid #E0E0E0; border-right: 1px solid #E0E0E0;
            margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05);
        }
        .mistake-border { border-left: 5px solid #FF5252 !important; }
        /* 自己的排名條 */
        .my-rank-bar {
            background-color: #E3F2FD; border-left: 5px solid #2196F3;
            padding: 15px; border-radius: 8px; margin-bottom: 20px;
            display: flex; justify-content: space-between; align-items: center;
        }
        .stButton button { border-radius: 8px; font-weight: 600; }
        h1, h2, h3 { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; color: #2C3E50; }
        hr { margin: 1em 0; border: 0; border-top: 1px solid #E0E0E0; }
        #MainMenu {visibility: hidden;} footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True)

inject_custom_css()

# ==============================================================================
#  2. 檔案與數據處理
# ==============================================================================
DB_FILE = "question_bank_db.json"
USER_FILE = "users.json"

# --- [設定] 圖片資料夾為 All_images ---
IMG_FOLDER = "All_images"
if not os.path.exists(IMG_FOLDER):
    try:
        os.makedirs(IMG_FOLDER)
    except Exception as e:
        st.error(f"無法建立圖片資料夾: {e}")

SCHOOL_CLASSES = [
    "1A", "1B", "1C", "1D", "2A", "2B", "2C", "2D", "3A", "3B", "3C", "3D",
    "4A", "4B", "4C", "4D", "4E", "5A", "5B", "5C", "5D", "5E", "6A", "6B",
    "6C", "6D", "6E", "老師/管理員", "其他"
]

# [修正] 更穩健的讀取函數
def load_json(file_path):
    # 如果檔案根本不存在，回傳空列表讓程式建立新檔
    if not os.path.exists(file_path):
        return {} if "users" in file_path else []

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read().strip()
            # 如果檔案存在但內容是空的，回傳空列表
            if not content:
                return {} if "users" in file_path else []
            return json.loads(content)
    except Exception as e:
        # 如果 JSON 格式損壞，印出錯誤但回傳空列表 (避免程式崩潰)
        # 注意：如果這裡回傳空列表，下次存檔會覆蓋壞掉的檔案。
        # 但既然你希望簡單處理，我們先維持這樣，重點在下面的 save 函數要做型別轉換
        print(f"讀取錯誤 {file_path}: {e}")
        return {} if "users" in file_path else []

def save_json(file_path, data):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# --- 圖片處理工具 (修復版) ---
def save_uploaded_image(uploaded_file):
    """
    將上傳的圖片存到 All_images 資料夾，並回傳完整路徑。
    使用時間戳記防止檔名衝突。
    """
    if uploaded_file is None:
        return None

    # 再次確保資料夾存在
    if not os.path.exists(IMG_FOLDER):
        os.makedirs(IMG_FOLDER)

    timestamp = int(time.time())
    # 清理檔名，只保留安全字符
    clean_name = "".join(c for c in uploaded_file.name if c.isalnum() or c in "._-")
    filename = f"{timestamp}_{clean_name}"
    file_path = os.path.join(IMG_FOLDER, filename)

    try:
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        return file_path
    except Exception as e:
        st.error(f"圖片儲存失敗: {e}")
        return None

def get_img_path(img_url):
    """
    [重要修復] 圖片路徑解析工具
    如果檔案不存在，必須回傳 None，否則 st.image 會崩潰
    """
    if not img_url:
        return None

    if img_url.startswith("uploaded:"):
        fname = img_url.replace("uploaded:", "")
        full_path = os.path.join(IMG_FOLDER, fname)

        # 這是關鍵修復：檢查檔案是否真的存在
        if os.path.exists(full_path):
            return full_path
        else:
            # 如果資料庫有紀錄但檔案不見了，回傳 None 避免報錯
            # 你也可以選擇回傳一個預設的「圖片遺失」圖示路徑
            return None 

    return img_url

def image_input_component(label, key_prefix, current_val=None):
    """
    圖片上傳元件 (防重複儲存修正版)
    """
    # 檢查是否已有圖片字串
    has_image = current_val and current_val.startswith("uploaded:")

    # 建立一個專屬的 key 來記錄「剛剛存過的檔案」
    # 結構: st.session_state['new_main_img_cache'] = {'name': 'abc.jpg', 'size': 1024, 'saved_val': 'uploaded:123_abc.jpg'}
    cache_key = f"{key_prefix}_cache"

    up_file = st.file_uploader(f" 📂  上傳 {label} (支援 PNG, JPG)", type=['png', 'jpg', 'jpeg'], key=f"{key_prefix}_up")

    if up_file:
        # 1. 檢查這個檔案是否跟「上一次存的」一樣 (比對檔名和大小)
        file_signature = (up_file.name, up_file.size)

        if cache_key in st.session_state and st.session_state[cache_key]['sig'] == file_signature:
            # 如果完全一樣，直接回傳上次存好的路徑，不要再存一次！
            return st.session_state[cache_key]['val']

        # 2. 如果是新檔案 (或第一次上傳)，執行儲存
        saved_path = save_uploaded_image(up_file)
        if saved_path:
            filename = os.path.basename(saved_path)
            db_val = f"uploaded:{filename}"

            # 更新快取紀錄
            st.session_state[cache_key] = {
                'sig': file_signature,
                'val': db_val
            }
            return db_val
        else:
            return current_val

    else:
        # 如果使用者移除了檔案，也要清除快取紀錄
        if cache_key in st.session_state:
            del st.session_state[cache_key]

        # 3. 如果沒有新上傳，顯示舊有的 (編輯模式用)
        if has_image:
            fname = current_val.replace('uploaded:', '')
            # 檢查檔案是否存在
            full_p = os.path.join(IMG_FOLDER, fname)
            if os.path.exists(full_p):
                st.caption(f" ✅  目前已使用圖片: {fname}")
                st.image(full_p, width=150)
            else:
                st.caption(f" ⚠️  圖片連結已失效 (檔案遺失): {fname}")
            return current_val

    return ""

def get_questions():
    data = load_json(DB_FILE)
    if isinstance(data, list):
        for q in data:
            if 'grade' not in q: q['grade'] = "DSE"
            if 'sub_topic' not in q: q['sub_topic'] = "General"
            if 'option_imgs' not in q:
                q['option_imgs'] = {"A": "", "B": "", "C": "", "D": ""}
        return data
    return []

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def load_users():
    return load_json(USER_FILE)

def save_users(u):
    save_json(USER_FILE, u)

# --- 數據分析函數 ---
def get_all_students_dataframe():
    users = load_users()
    all_records = []
    for username, data in users.items():
        history = data.get('history', [])
        if not history:
            all_records.append({
                "學生姓名": username,
                "班級": data.get('class', '未分類'),
                "得分": None,
                "滿分": None,
                "百分比": None,
                "課題": None,
                "日期": None
            })
        else:
            for h in history:
                score = h.get('score', 0)
                total = h.get('total', 1)
                pct = round((score / total) * 100, 1)
                folder_name = h.get('folder', h.get('exam_name', '綜合'))
                all_records.append({
                    "學生姓名": username,
                    "班級": data.get('class', '未分類'),
                    "得分": score,
                    "滿分": total,
                    "百分比": pct,
                    "課題": folder_name,
                    "日期": h.get('date', '')
                })
    return pd.DataFrame(all_records)

# ==============================================================================
#  3. Session State
# ==============================================================================
if 'logged_in_user' not in st.session_state:
    st.session_state.logged_in_user = None

base_field_keys = [
    'q_number', 'q_text', 'img_url', 'opt_a', 'opt_b', 'opt_c', 'opt_d',
    'opt_a_img', 'opt_b_img', 'opt_c_img', 'opt_d_img', 'correct_opt'
]
keys = [
    'edit_index',
    'dse_mode_active',
    'dse_questions',
    'dse_current_index',
    'dse_score',
    'dse_history',
    'dse_exam_name',
    'dse_result_saved',
    'mistake_mode_active',
    'mistake_qs',
    'mistake_idx',
    'mistake_score',
    'mistake_history',
    'exam_end_time',
    'selected_grade',
    'selected_exist_folder',
    'selected_sub_topic',
    'edit_grade_sel',
    'new_grade_input',
    'new_folder_input',
    'new_sub_input',
    'manage_user_search',
    'folder_selection_mode'
]

for k in base_field_keys:
    keys.append(f"new_{k}")
    keys.append(f"edit_{k}")

for k in keys:
    if k not in st.session_state:
        if 'index' in k or 'score' in k: st.session_state[k] = 0
        elif 'history' in k or 'questions' in k or 'qs' in k:
            st.session_state[k] = []
        elif 'active' in k or 'saved' in k:
            st.session_state[k] = False
        elif 'correct_opt' in k:
            st.session_state[k] = "A"
        elif k in ['edit_index', 'exam_end_time']:
            st.session_state[k] = None
        elif k == 'dse_exam_name':
            st.session_state[k] = "綜合測驗"
        elif k == 'folder_selection_mode':
            st.session_state[k] = "加入現有資料夾"
        else:
            st.session_state[k] = ""

# ==============================================================================
#  4. 邏輯處理 (Callbacks)
# ==============================================================================
def save_question_callback(target_grade, target_folder, target_sub):
    # 判斷是新增還是編輯模式
    if st.session_state.edit_index is not None:
        prefix = "edit_"
    else:
        prefix = "new_"

    # 建構新題目物件
    new_q = {
        "grade": target_grade,
        "folder": target_folder,
        "sub_topic": target_sub,
        "q_number": st.session_state[f"{prefix}q_number"],
        "img_url": st.session_state[f"{prefix}img_url"],
        "q_text": st.session_state[f"{prefix}q_text"],
        "options": {
            "A": st.session_state[f"{prefix}opt_a"],
            "B": st.session_state[f"{prefix}opt_b"],
            "C": st.session_state[f"{prefix}opt_c"],
            "D": st.session_state[f"{prefix}opt_d"]
        },
        "option_imgs": {
            "A": st.session_state[f"{prefix}opt_a_img"],
            "B": st.session_state[f"{prefix}opt_b_img"],
            "C": st.session_state[f"{prefix}opt_c_img"],
            "D": st.session_state[f"{prefix}opt_d_img"]
        },
        "correct_option": st.session_state[f"{prefix}correct_opt"]
    }

    # 1. 讀取現有資料
    data = load_json(DB_FILE)

    # [關鍵修復]：確保 data 絕對是 List (列表)
    # 如果因為舊版本代碼存成了 Dict (字典)，或是讀取到奇怪格式，強制轉為 List
    if isinstance(data, dict):
        # 嘗試保留字典內的資料，如果無法保留則轉為空列表
        if "q_text" in data and isinstance(data["q_text"], list):
            data = data["q_text"]
        else:
            # 如果是未知的字典格式，為了不覆蓋，我們將它放入列表 (或視為空)
            # 這裡選擇將其轉為空列表重新開始，或者你可以選擇 data = [data] 來保留該字典
            # 為了保險起見，若格式錯誤，我們假設它是一個空列表，但這通常是因為舊資料已經壞了
            data = []

    if not isinstance(data, list):
        data = []

    # 2. 執行新增或編輯
    if st.session_state.edit_index is not None:
        # --- 編輯模式 ---
        idx = st.session_state.edit_index
        if 0 <= idx < len(data):
            data[idx] = new_q
            save_json(DB_FILE, data)
            st.toast("更新成功！", icon="🔄")
            st.session_state.edit_index = None
    else:
        # --- 新增模式 ---
        data.append(new_q) # 這裡是 Append，確保是在舊資料「後面」新增
        save_json(DB_FILE, data)
        st.toast("新增成功！", icon="💾")

def load_question_into_editor(idx, q_data):
    st.session_state.edit_q_number = q_data.get('q_number', '')
    st.session_state.edit_q_text = q_data['q_text']
    st.session_state.edit_img_url = q_data.get('img_url', '')
    st.session_state.edit_opt_a = q_data['options']['A']
    st.session_state.edit_opt_b = q_data['options']['B']
    st.session_state.edit_opt_c = q_data['options']['C']
    st.session_state.edit_opt_d = q_data['options']['D']
    imgs = q_data.get('option_imgs', {})
    st.session_state.edit_opt_a_img = imgs.get('A', '')
    st.session_state.edit_opt_b_img = imgs.get('B', '')
    st.session_state.edit_opt_c_img = imgs.get('C', '')
    st.session_state.edit_opt_d_img = imgs.get('D', '')
    st.session_state.edit_correct_opt = q_data['correct_option']
    st.session_state.edit_grade_sel = q_data.get('grade', 'DSE')
    st.session_state.selected_exist_folder = q_data['folder']
    st.session_state.selected_sub_topic = q_data.get('sub_topic', 'General')
    st.session_state.edit_index = idx
    st.session_state.folder_selection_mode = "加入現有資料夾"
    st.toast("已載入編輯介面", icon="📝")

def delete_question_callback(idx):
    data = load_json(DB_FILE)
    if 0 <= idx < len(data):
        del data[idx]
        save_json(DB_FILE, data)
        if st.session_state.edit_index == idx:
            st.session_state.edit_index = None
        st.toast("已刪除", icon="👋")

def login_user(username, password):
    users = load_users()
    return username in users and users[username]["password"] == hash_password(password)

def register_user(username, password, class_name):
    users = load_users()
    if username in users: return False, "使用者名稱已存在"
    users[username] = {
        "password": hash_password(password),
        "class": class_name,
        "history": [],
        "mistakes": []
    }
    save_users(users)
    return True, "註冊成功"

def save_exam_result(username, score, total, wrong_questions, exam_name="綜合測驗"):
    users = load_users()
    if username in users:
        record = {
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "exam_name": exam_name,
            "score": score,
            "total": total,
            "percentage": round((score / total) * 100, 1) if total > 0 else 0
        }
        users[username]["history"].append(record)
        for wq in wrong_questions:
            exists = any(ex['q_text'] == wq['q_text']
                         for ex in users[username]["mistakes"])
            if not exists:
                users[username]["mistakes"].append({
                    "q_text": wq['q_text'],
                    "grade": wq.get('grade', 'DSE'),
                    "folder": wq.get('folder', '未分類'),
                    "sub_topic": wq.get('sub_topic', '一般'),
                    "img_url": wq.get('img_url', ''),
                    "options": wq['options'],
                    "option_imgs": wq.get('option_imgs', {}),
                    "correct_option": wq['correct_option'],
                    "user_choice": wq.get('user_choice', ''),
                    "saved_at": datetime.datetime.now().strftime("%Y-%m-%d")
                })
        save_users(users)

def render_options_interactive(q):
    st.markdown("##### 選擇答案：")
    opt_imgs = q.get('option_imgs', {})

    with st.container():
        c1, c2 = st.columns(2)
        with c1:
            st.info(f"**A.** {q['options']['A']}")
            path_a = get_img_path(opt_imgs.get("A"))
            if path_a: st.image(path_a)

            st.info(f"**C.** {q['options']['C']}")
            path_c = get_img_path(opt_imgs.get("C"))
            if path_c: st.image(path_c)

        with c2:
            st.info(f"**B.** {q['options']['B']}")
            path_b = get_img_path(opt_imgs.get("B"))
            if path_b: st.image(path_b)

            st.info(f"**D.** {q['options']['D']}")
            path_d = get_img_path(opt_imgs.get("D"))
            if path_d: st.image(path_d)

def get_tier(score):
    if score >= 90: return "  👑   王者 (Challenger)"
    elif score >= 80: return "  💎   鑽石 (Diamond)"
    elif score >= 70: return "  📀   白金 (Platinum)"
    elif score >= 60: return "  🥇   黃金 (Gold)"
    elif score >= 50: return "  🥈   白銀 (Silver)"
    else: return "  🥉   青銅 (Bronze)"

# ==============================================================================
#    🔒   登入頁面
# ==============================================================================
if st.session_state.logged_in_user is None:
    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.markdown(
            "<div style='text-align: center; padding: 40px;'><h1>  🎓   Math DSE School</h1><p>全方位數學訓練系統 (Class Edition)</p></div>",
            unsafe_allow_html=True)
        t1, t2 = st.tabs(["  🔑   學生/老師登入", "  📝   新學生註冊"])
        with t1:
            with st.form("login"):
                u = st.text_input("使用者名稱 (Username)")
                p = st.text_input("密碼 (Password)", type="password")
                if st.form_submit_button("登入", type="primary", use_container_width=True):
                    if login_user(u, p):
                        st.session_state.logged_in_user = u
                        st.success("登入成功！")
                        safe_rerun()
                    else:
                        st.error("錯誤的使用者名稱或密碼")
        with t2:
            with st.form("reg"):
                ru = st.text_input("設定使用者名稱 (例如: ChanTaiMan)")
                rp = st.text_input("設定密碼", type="password")
                rc = st.selectbox("選擇班級", SCHOOL_CLASSES)
                if st.form_submit_button("註冊帳號", use_container_width=True):
                    if not ru or not rp:
                        st.error("請填寫所有欄位")
                    else:
                        ok, msg = register_user(ru, rp, rc)
                        if ok: st.success(msg)
                        else: st.error(msg)
    st.stop()

# ==============================================================================
#    🚀   主介面
# ==============================================================================
current_user = st.session_state.logged_in_user
questions = get_questions()
users_db = load_users()
curr_user_data = users_db.get(current_user, {})
user_class = curr_user_data.get('class', '未分班')

with st.sidebar:
    st.markdown(f"###   👤   {current_user}")
    st.markdown(f"**班級：** `{user_class}`")

    if st.session_state.dse_mode_active and st.session_state.exam_end_time:
        rem = st.session_state.exam_end_time - datetime.datetime.now()
        if rem.total_seconds() > 0:
            m, s = int(rem.total_seconds() // 60), int(rem.total_seconds() % 60)
            st.warning(f"  ⏳   {m}:{s:02d}")
        else:
            st.error("  ⏰   Time's up!")

    st.markdown("---")
    menu = st.radio("導航", [
        "  📊   儀表板", "  🏆   模擬試卷", "  🔥   錯題重溫", "  👑   龍虎榜", "  👨‍🏫   老師後台", "  ⚙️   題庫管理"
    ], label_visibility="collapsed")
    st.markdown("---")

    # 除錯資訊：顯示圖片資料夾狀態
    if os.path.exists(IMG_FOLDER):
        count = len(os.listdir(IMG_FOLDER))
        st.caption(f"📁 圖片庫 ({count} files)")
    else:
        st.caption("⚠️ 圖片庫資料夾遺失")

    if st.button("  🚪   Logout", use_container_width=True):
        st.session_state.logged_in_user = None
        safe_rerun()

# --- 1. Dashboard ---
if "儀表板" in menu:
    st.title(f"  📊   學習戰情室 ({user_class})")
    hist = curr_user_data.get("history", [])
    mistakes = curr_user_data.get("mistakes", [])

    if hist:
        df_hist = pd.DataFrame(hist)
        if 'percentage' not in df_hist.columns: df_hist['percentage'] = 0
        if 'exam_name' not in df_hist.columns: df_hist['exam_name'] = "綜合測驗"
        df_hist['date_short'] = df_hist['date'].apply(lambda x: x.split(' ')[0])

        avg_score = df_hist['percentage'].mean()
        total_qs = df_hist['total'].sum()
        total_tests = len(hist)
    else:
        avg_score, total_qs, total_tests = 0, 0, 0
        df_hist = pd.DataFrame()

    c1, c2, c3, c4 = st.columns(4)

    def kpi_card(col, title, value, sub_text, color="#4E8DF5"):
        col.markdown(f"""
        <div class="metric-card" style="border-top: 4px solid {color};">
            <h3 style="color:{color}; margin:0; font-size: 28px;">{value}</h3>
            <p style="margin:5px 0 0 0; font-weight:bold; color:#555;">{title}</p>
            <small style="color:#888;">{sub_text}</small>
        </div>
        """, unsafe_allow_html=True)

    kpi_card(c1, "總刷題數", total_qs, f"完成 {total_tests} 份試卷", "#2196F3")
    kpi_card(c2, "平均得分率", f"{avg_score:.1f}%", "綜合表現", "#4CAF50" if avg_score >= 50 else "#FF9800")
    kpi_card(c3, "累積錯題", len(mistakes), "待重溫題目", "#F44336")

    trend_text = "尚無數據"
    trend_color = "#9E9E9E"
    if len(hist) >= 2:
        diff = hist[-1]['percentage'] - hist[-2]['percentage']
        if diff > 0:
            trend_text = f" ⬆️   進步 {diff:.1f}%"
            trend_color = "#4CAF50"
        else:
            trend_text = f" ⬇️   退步 {abs(diff):.1f}%"
            trend_color = "#FF5252"
    kpi_card(c4, "近期趨勢", trend_text, "與上次相比", trend_color)

    st.markdown("---")

    if not hist:
        st.info("  👋   歡迎來到數學大師！請先去「模擬試卷」完成第一次測驗。")
    else:
        col_charts_1, col_charts_2 = st.columns([2, 1])
        with col_charts_1:
            st.markdown("##### 📈 成績走勢")
            if not df_hist.empty:
                fig_line = px.area(df_hist, x='date', y='percentage', markers=True, color_discrete_sequence=['#4E8DF5'])
                fig_line.update_layout(yaxis_title="得分率 (%)", xaxis_title="", yaxis=dict(range=[0, 100]), height=350,
                                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig_line, use_container_width=True)

        with col_charts_2:
            st.markdown("##### 🎯 弱點分佈")
            if mistakes:
                mistake_counts = {}
                for m in mistakes:
                    f = m.get('folder', 'General')
                    mistake_counts[f] = mistake_counts.get(f, 0) + 1

                df_radar = pd.DataFrame({
                    'Topic': list(mistake_counts.keys()),
                    'Errors': list(mistake_counts.values())
                })
                fig_radar = px.bar(df_radar, x='Errors', y='Topic', orientation='h', color='Errors', color_continuous_scale='Reds')
                fig_radar.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=350,
                                        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig_radar, use_container_width=True)
            else:
                st.success("無錯題！")

# --- 2. Exam Mode ---
elif "模擬試卷" in menu:
    st.title("  🏆   模擬試卷")
    if not st.session_state.dse_mode_active:
        st.markdown('<div class="question-card">', unsafe_allow_html=True)
        all_grades = sorted(list(set(q.get('grade', 'DSE') for q in questions)))
        sel_grade = st.selectbox("1. 選擇年級 (Grade)", all_grades)

        qs_in_grade = [q for q in questions if q.get('grade') == sel_grade]
        c1, c2 = st.columns(2)
        with c1:
            folders = sorted(list(set(q.get('folder') for q in qs_in_grade)))
            sel_f = st.selectbox("2. 選擇主課題 (Topic)", folders)
            time_opts = ["75 分鐘", "60 分鐘", "45 分鐘", "無限時"]
            sel_time = st.selectbox("4. 考試時限", time_opts)
        with c2:
            qs_in_f = [q for q in qs_in_grade if q.get('folder') == sel_f]
            subs = ["全部 (All)"] + sorted(list(set(q.get('sub_topic', 'General') for q in qs_in_f)))
            sel_sub = st.selectbox("3. 選擇子課題 (Sub-topic)", subs)

        if st.button("  🚀   開始考試", type="primary", use_container_width=True):
            if sel_sub == "全部 (All)":
                final_qs = qs_in_f
                exam_name = f"[{sel_grade}] {sel_f} (全卷)"
            else:
                final_qs = [q for q in qs_in_f if q.get('sub_topic') == sel_sub]
                exam_name = f"[{sel_grade}] {sel_f} - {sel_sub}"

            if final_qs:
                random.shuffle(final_qs)
                st.session_state.dse_questions = final_qs
                st.session_state.dse_current_index = 0
                st.session_state.dse_score = 0
                st.session_state.dse_history = []
                st.session_state.dse_exam_name = exam_name
                st.session_state.dse_mode_active = True
                st.session_state.dse_result_saved = False

                if "無限" not in sel_time:
                    mins = int(sel_time.split(" ")[0])
                    st.session_state.exam_end_time = datetime.datetime.now() + datetime.timedelta(minutes=mins)
                else:
                    st.session_state.exam_end_time = None
                safe_rerun()
            else:
                st.warning("無題目")
        st.markdown('</div>', unsafe_allow_html=True)
    else:
        qs = st.session_state.dse_questions
        idx = st.session_state.dse_current_index

        st.caption(f"  📝   正在進行：{st.session_state.dse_exam_name}")
        if idx < len(qs):
            q = qs[idx]
            st.progress((idx) / len(qs), text=f"Q{idx+1}/{len(qs)}")

            c1, c2 = st.columns([1.5, 1])
            with c1:
                header_html = f"""
                <div class='q-header'>
                    <h4>Q{q.get('q_number', idx+1)} ({q.get('grade')})</h4>
                    <span style='background:#E3F2FD; color:#1565C0; padding:4px 8px; border-radius:4px;'>{q.get('sub_topic')}</span>
                    <hr style='margin-bottom:0;'>
                </div>
                """
                st.markdown(header_html, unsafe_allow_html=True)
                st.markdown("<div class='q-body'>", unsafe_allow_html=True)
                st.markdown(q['q_text'])

                # [安全檢查]
                q_img_path = get_img_path(q.get('img_url'))
                if q_img_path:
                    st.image(q_img_path)

                st.markdown("</div>", unsafe_allow_html=True)

            with c2:
                st.markdown('<div class="metric-card" style="text-align:left;">', unsafe_allow_html=True)
                render_options_interactive(q)
                st.markdown("---")
                with st.form(f"ex_{idx}"):
                    ans = st.radio("Answer:", ["A", "B", "C", "D"], horizontal=True)
                    if st.form_submit_button("Next ➡️ "):
                        corr = (ans == q['correct_option'])
                        if corr:
                            st.session_state.dse_score += 1
                        st.session_state.dse_history.append({
                            "q_obj": q,
                            "is_correct": corr,
                            "user_ans": ans
                        })
                        st.session_state.dse_current_index += 1
                        safe_rerun()
                st.markdown('</div>', unsafe_allow_html=True)
        else:
            sc = st.session_state.dse_score
            tot = len(qs)
            st.markdown(f"<div class='metric-card'><h1>考試結束</h1><h2>得分: {sc}/{tot}</h2></div>", unsafe_allow_html=True)

            if not st.session_state.dse_result_saved:
                wqs = [h['q_obj'] | {'user_choice': h['user_ans']} for h in st.session_state.dse_history if not h['is_correct']]
                save_exam_result(current_user, sc, tot, wqs, st.session_state.dse_exam_name)
                st.session_state.dse_result_saved = True
                st.toast(" ✅   成績已儲存")

            if st.button("返回"):
                st.session_state.dse_mode_active = False
                safe_rerun()

# --- 3. Mistakes ---
elif "錯題重溫" in menu:
    st.title("  🔥   錯題重溫")
    mistakes = curr_user_data.get("mistakes", [])

    if not st.session_state.mistake_mode_active:
        if not mistakes:
            st.success("無錯題！")
        else:
            st.markdown('<div class="question-card">', unsafe_allow_html=True)
            grades = ["全部"] + sorted(list(set(m.get('grade', 'DSE') for m in mistakes)))
            sel_g = st.selectbox("篩選年級", grades)
            ms_g = mistakes if sel_g == "全部" else [m for m in mistakes if m.get('grade') == sel_g]

            c1, c2 = st.columns(2)
            folders = ["全部"] + sorted(list(set(m.get('folder', 'Un') for m in ms_g)))
            sel_f = c1.selectbox("篩選課題", folders)
            ms_f = ms_g if sel_f == "全部" else [m for m in ms_g if m.get('folder') == sel_f]

            subs = ["全部"] + sorted(list(set(m.get('sub_topic', 'Gen') for m in ms_f)))
            sel_sub = c2.selectbox("篩選子課題", subs)
            final_ms = ms_f if sel_sub == "全部" else [m for m in ms_f if m.get('sub_topic') == sel_sub]

            st.markdown(f"**共發現 {len(final_ms)} 題**")
            if final_ms and st.button("開始重溫", type="primary"):
                st.session_state.mistake_qs = final_ms
                st.session_state.mistake_idx = 0
                st.session_state.mistake_score = 0
                st.session_state.mistake_history = []
                st.session_state.mistake_mode_active = True
                safe_rerun()
            st.markdown('</div>', unsafe_allow_html=True)
    else:
        qs = st.session_state.mistake_qs
        idx = st.session_state.mistake_idx

        if idx < len(qs):
            q = qs[idx]
            st.progress((idx) / len(qs), text="Progress")
            c1, c2 = st.columns([1.5, 1])
            with c1:
                header_html = f"""
                <div class='q-header mistake-border'>
                    <h4>Review Q{idx+1} ({q.get('grade')})</h4>
                    <hr style='margin-bottom:0;'>
                </div>
                """
                st.markdown(header_html, unsafe_allow_html=True)
                st.markdown("<div class='q-body mistake-border'>", unsafe_allow_html=True)
                st.markdown(q['q_text'])

                m_img_path = get_img_path(q.get('img_url'))
                if m_img_path:
                    st.image(m_img_path)

                st.markdown("</div>", unsafe_allow_html=True)
            with c2:
                st.markdown("<div class='metric-card'>", unsafe_allow_html=True)
                render_options_interactive(q)
                with st.form(f"m_{idx}"):
                    ans = st.radio("Ans:", ["A", "B", "C", "D"], horizontal=True)
                    if st.form_submit_button("Check"):
                        corr = (ans == q['correct_option'])
                        if corr: st.session_state.mistake_score += 1
                        st.session_state.mistake_history.append({
                            "q_obj": q,
                            "is_correct": corr
                        })
                        st.session_state.mistake_idx += 1
                        safe_rerun()
                st.markdown("</div>", unsafe_allow_html=True)
        else:
            cor = [h['q_obj'] for h in st.session_state.mistake_history if h['is_correct']]
            st.markdown(f"## 答對 {st.session_state.mistake_score}/{len(qs)}")
            if cor and st.button(f"  🧹   移除已學會的 {len(cor)} 題", type="primary"):
                users = load_users()
                cur_m = users[current_user]["mistakes"]
                cor_txt = [x['q_text'] for x in cor]
                users[current_user]["mistakes"] = [m for m in cur_m if m['q_text'] not in cor_txt]
                save_users(users)
                st.success("已更新錯題庫")
                st.session_state.mistake_mode_active = False
                safe_rerun()
            if st.button("返回"):
                st.session_state.mistake_mode_active = False
                safe_rerun()

# --- 4. Leaderboard ---
elif "龍虎榜" in menu:
    st.title("  🏆   Math DSE 英雄榜")
    users = load_users()
    real_time_user_data = users.get(current_user, {})
    real_time_class = real_time_user_data.get('class', '未分班').strip()

    c_filter, c_quote = st.columns([1, 3])
    with c_filter:
        rank_options = ["全校 (Global)"] + SCHOOL_CLASSES
        default_idx = 0
        if real_time_class in rank_options:
            default_idx = rank_options.index(real_time_class)
        view_class = st.selectbox("  ⚔️   選擇戰區 (Zone)", rank_options, index=default_idx)

    with c_quote:
        if view_class == "全校 (Global)":
            st.info("  💡   只有最勤奮的數學大師才能登上【全校】榮耀之巔！")
        else:
            if view_class == real_time_class:
                st.success(f"  🔥   你已加入 【{view_class}】 戰區，現在為了班級的榮譽而戰！")
            else:
                st.info(f"  👀   你正在查看 【{view_class}】 的戰況。")

    leaderboard_data = []
    for u, d in users.items():
        u_cls = d.get('class', '未分班').strip()
        if view_class == "全校 (Global)" or view_class == u_cls:
            h = d.get('history', [])
            if h:
                avg = sum(x['percentage'] for x in h) / len(h)
                total_q = sum(x['total'] for x in h)
                tests_taken = len(h)
            else:
                avg, total_q, tests_taken = 0, 0, 0

            leaderboard_data.append({
                "username": u,
                "class": u_cls,
                "avg_score": avg,
                "tests_taken": tests_taken,
                "total_q": total_q,
                "tier": get_tier(avg)
            })

    if not leaderboard_data:
        st.warning(f"  ⚔️   {view_class} 戰區目前尚無任何學生註冊！")
    else:
        df_rank = pd.DataFrame(leaderboard_data)
        df_rank = df_rank.sort_values(by=["avg_score", "tests_taken"], ascending=[False, False]).reset_index(drop=True)
        df_rank.index += 1

        my_rank_info = df_rank[df_rank['username'] == current_user]
        if not my_rank_info.empty:
            my_r = my_rank_info.index[0]
            my_s = my_rank_info.iloc[0]['avg_score']
            st.markdown(f"""
            <div class="my-rank-bar">
                <div>
                    <span style="font-size:20px;">  👋   嗨，<b>{current_user}</b></span>
                    <br><span style="color:#666;">你目前在 <b>{view_class}</b> 的排名是 <b>#{my_r}</b></span>
                </div>
                <div style="text-align:right;">
                    <span style="font-size:24px; font-weight:bold; color:#2196F3;">{my_s:.1f}%</span>
                    <br><span style="font-size:12px; background:#BBDEFB; color:#1565C0; padding:2px 8px; border-radius:10px;">{get_tier(my_s)}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.dataframe(df_rank, use_container_width=True)

# --- 5. 老師後台 ---
elif "老師後台" in menu:
    st.title("  👨‍🏫   老師後台管理系統")
    tab_analytics, tab_manage = st.tabs(["  📊   數據分析 (Analytics)", "  👥   學生帳號管理 (Admin)"])

    with tab_analytics:
        st.subheader("教學數據中心")
        df = get_all_students_dataframe()
        if df.empty:
            st.warning("  ⚠️   目前沒有任何學生數據。")
        else:
            st.markdown("###  🔎   數據篩選")
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                unique_classes = sorted([str(c) for c in df["班級"].unique() if c is not None])
                all_classes = ["全部"] + unique_classes
                filter_class = st.selectbox("選擇班級", all_classes)

            df_view = df.copy()
            if filter_class != "全部":
                df_view = df_view[df_view["班級"] == filter_class]

            st.dataframe(df_view, use_container_width=True)

    with tab_manage:
        st.subheader("  👥   學生帳號列表")
        all_users = load_users()
        if not all_users:
            st.warning("目前無使用者")
        else:
            # 轉換為 DataFrame 顯示
            user_list = []
            for u, data in all_users.items():
                user_list.append({
                    "帳號 (Username)": u,
                    "班級 (Class)": data.get('class', 'Unknown'),
                    "註冊時間": "N/A" # JSON 未存
                })
            df_users = pd.DataFrame(user_list)
            st.dataframe(df_users, use_container_width=True)

            st.markdown("---")
            st.subheader("  🛠️   帳號操作")

            c_m1, c_m2 = st.columns(2)
            with c_m1:
                target_u = st.selectbox("選擇操作對象", list(all_users.keys()))
                new_class = st.selectbox("修改班級", SCHOOL_CLASSES, index=0)
                if st.button("更新班級"):
                    all_users[target_u]['class'] = new_class
                    save_users(all_users)
                    st.success(f"已將 {target_u} 移至 {new_class}")
                    safe_rerun()

            with c_m2:
                new_pwd = st.text_input("重設密碼 (留空不修改)")
                if st.button("確認重設密碼"):
                    if new_pwd:
                        all_users[target_u]['password'] = hash_password(new_pwd)
                        save_users(all_users)
                        st.success(f"已重設 {target_u} 的密碼")
                    else:
                        st.warning("請輸入新密碼")

            st.markdown("---")
            with st.expander("🗑️ 危險區域：刪除帳號"):
                st.error("警告：此操作無法復原！")
                del_target = st.selectbox("確認要刪除的帳號", ["(請選擇)"] + list(all_users.keys()))
                if st.button("永久刪除該使用者", type="primary"):
                    if del_target != "(請選擇)":
                        del all_users[del_target]
                        save_users(all_users)
                        st.success(f"已刪除 {del_target}")
                        safe_rerun()

# --- 6. 題庫管理 ---
elif "題庫管理" in menu:
    st.title("  ⚙️   題庫管理系統")

    # 權限檢查
    if "老師" not in curr_user_data.get('class', ''):
        st.warning("⚠️ 注意：你目前的身份並非「老師」，但系統已暫時開放權限供測試。")

    if True: # 強制進入
        tab_add, tab_list = st.tabs(["  📝   新增/編輯題目", "  📂   題目列表與管理"])

        with tab_add:
            st.subheader("新增或編輯題目")
            is_edit = (st.session_state.edit_index is not None)
            prefix = "edit_" if is_edit else "new_"

            if is_edit:
                st.info(f"正在編輯模式 (Index: {st.session_state.edit_index})")
                if st.button("取消編輯"):
                    st.session_state.edit_index = None
                    safe_rerun()

            # ---------------------------------------------------------
            # 1. 年級選擇 (Grade) - 這是篩選的第一層
            # ---------------------------------------------------------
            grade_opts = ["F1", "F2", "F3", "F4", "F5", "F6", "DSE"]
            # 如果是編輯模式，嘗試抓取原本的 index
            g_idx = 0
            if is_edit:
                cur_g = st.session_state.edit_grade_sel
                if cur_g in grade_opts: g_idx = grade_opts.index(cur_g)

            sel_g = st.selectbox("1. 選擇年級 (Grade)", grade_opts, index=g_idx, key=f"{prefix}grade_sel")

            st.markdown("---")

            # ---------------------------------------------------------
            # 2. 資料夾模式選擇 (Folder)
            # ---------------------------------------------------------
            # [核心邏輯] 根據選擇的年級 (sel_g) 篩選出該年級現有的資料夾
            # data structure: q['grade'], q['folder']
            filtered_folders = sorted(list(set(
                q.get('folder', '未分類') for q in questions 
                if q.get('grade') == sel_g
            )))

            # 如果該年級還沒有資料夾，提示目前為空
            has_existing_folders = len(filtered_folders) > 0
            if not has_existing_folders:
                filtered_folders = ["(此年級尚無資料夾)"]

            folder_mode = st.radio("2. 📂 選擇資料夾模式", 
                                   ["加入現有資料夾", "建立新資料夾 (New Folder)"], 
                                   horizontal=True,
                                   key=f"{prefix}folder_mode")

            # ---------------------------------------------------------
            # 3. 根據模式顯示對應輸入框 (Folder & Sub-topic)
            # ---------------------------------------------------------
            c_folder, c_sub = st.columns(2)
            final_folder = ""
            final_sub = ""

            with c_folder:
                if folder_mode == "加入現有資料夾":
                    if not has_existing_folders:
                        st.warning(f"目前 {sel_g} 年級還沒有建立過資料夾，請切換至「建立新資料夾」。")
                        final_folder = "" # 強制無效，逼使用者切換
                    else:
                        # 編輯模式下，嘗試自動選取原有的 folder
                        f_idx = 0
                        if is_edit:
                            def_f = st.session_state.selected_exist_folder
                            if def_f in filtered_folders:
                                f_idx = filtered_folders.index(def_f)

                        sel_exist = st.selectbox(f"選擇 {sel_g} 的現有課題", filtered_folders, index=f_idx, key=f"{prefix}sel_exist_f")
                        final_folder = sel_exist
                else:
                    new_f = st.text_input("輸入新資料夾名稱", key=f"{prefix}new_folder_txt")
                    final_folder = new_f

            with c_sub:
                # [核心邏輯] 子課題 (Sub-topic) 也進行連動篩選
                # 只有當「加入現有資料夾」且「已選定資料夾」時，才篩選子課題
                if folder_mode == "加入現有資料夾" and final_folder:
                    # 找出該 年級 + 資料夾 下的所有子課題
                    existing_subs = sorted(list(set(
                        q.get('sub_topic', 'General') for q in questions
                        if q.get('grade') == sel_g and q.get('folder') == final_folder
                    )))

                    # 選單選項：讓使用者選擇現有，或者選擇「輸入新子課題」
                    sub_opts = ["(輸入新子課題)"] + existing_subs

                    # 編輯模式預設值處理
                    s_idx = 0
                    if is_edit:
                        def_s = st.session_state.selected_sub_topic
                        if def_s in existing_subs:
                            s_idx = sub_opts.index(def_s) # 對應到列表位置
                        else:
                            # 如果編輯的子課題不在列表中(罕見)，預設跳回輸入框
                            s_idx = 0

                    sel_sub_mode = st.selectbox("3. 選擇或輸入子課題", sub_opts, index=s_idx, key=f"{prefix}sel_sub_mode")

                    if sel_sub_mode == "(輸入新子課題)":
                        # 如果是編輯模式且剛好沒選到現有，預設填入原本的值
                        def_val = st.session_state.selected_sub_topic if is_edit else "General"
                        final_sub = st.text_input("輸入子課題名稱", value=def_val, key=f"{prefix}sub_input_manual")
                    else:
                        final_sub = sel_sub_mode
                else:
                    # 如果是建立新資料夾模式，子課題直接手填
                    def_val = st.session_state.selected_sub_topic if is_edit else "General"
                    final_sub = st.text_input("3. 子課題 (Sub-topic)", value=def_val, key=f"{prefix}sub_input_new")

            st.markdown("---")
            # 4. 題目內容
            st.text_input("題目編號 (選填)", key=f"{prefix}q_number")
            st.text_area("題目文字 (支援 LaTeX)", height=100, key=f"{prefix}q_text")

            current_img = st.session_state.get(f"{prefix}img_url", "")
            # 使用之前修復過的 image_input_component (包含防重複儲存功能)
            new_img_val = image_input_component("題目圖片", f"{prefix}main_img", current_img)
            st.session_state[f"{prefix}img_url"] = new_img_val

            st.markdown("---")
            st.markdown("##### 選項設定")
            c_opt1, c_opt2 = st.columns(2)
            with c_opt1:
                st.text_input("選項 A", key=f"{prefix}opt_a")
                cur_a = st.session_state.get(f"{prefix}opt_a_img", "")
                st.session_state[f"{prefix}opt_a_img"] = image_input_component("圖片 A", f"{prefix}img_a", cur_a)

                st.text_input("選項 C", key=f"{prefix}opt_c")
                cur_c = st.session_state.get(f"{prefix}opt_c_img", "")
                st.session_state[f"{prefix}opt_c_img"] = image_input_component("圖片 C", f"{prefix}img_c", cur_c)

            with c_opt2:
                st.text_input("選項 B", key=f"{prefix}opt_b")
                cur_b = st.session_state.get(f"{prefix}opt_b_img", "")
                st.session_state[f"{prefix}opt_b_img"] = image_input_component("圖片 B", f"{prefix}img_b", cur_b)

                st.text_input("選項 D", key=f"{prefix}opt_d")
                cur_d = st.session_state.get(f"{prefix}opt_d_img", "")
                st.session_state[f"{prefix}opt_d_img"] = image_input_component("圖片 D", f"{prefix}img_d", cur_d)

            st.markdown("---")
            # 確保正確答案選項在編輯時也能正確顯示
            ans_opts = ["A", "B", "C", "D"]
            ans_idx = 0
            if is_edit:
                cur_ans = st.session_state.edit_correct_opt
                if cur_ans in ans_opts: ans_idx = ans_opts.index(cur_ans)

            st.selectbox("正確答案", ans_opts, index=ans_idx, key=f"{prefix}correct_opt")

            if st.button(" 💾   儲存題目", type="primary", use_container_width=True):
                # 驗證
                if folder_mode == "加入現有資料夾" and not has_existing_folders:
                     st.error("此年級尚無資料夾，請選擇建立新資料夾！")
                elif not final_folder or not final_folder.strip():
                    st.error("資料夾名稱不能為空！")
                elif not st.session_state[f"{prefix}q_text"]:
                    st.error("題目文字不能為空")
                else:
                    save_question_callback(sel_g, final_folder, final_sub)
                    st.success(f"✅ 成功新增題目！已儲存至 [{sel_g}] > [{final_folder}] > [{final_sub}]")
                    time.sleep(1.5)
                    safe_rerun()

        with tab_list:
            st.subheader("📂 題目列表與管理")

            if not questions:
                st.info("目前資料庫中沒有題目。")
            else:
                # ---------------------------------------------------------
                # 1. 篩選工具列 (Filter Toolbar)
                # ---------------------------------------------------------
                st.markdown("##### 🔎 搜尋與篩選")
                c_f1, c_f2, c_f3 = st.columns(3)

                # [Level 1] 年級篩選
                all_grades_in_db = sorted(list(set(q.get('grade', 'DSE') for q in questions)))
                filter_grade = c_f1.selectbox("篩選年級", ["全部 (All)"] + all_grades_in_db)

                # [Level 2] 課題篩選 (根據年級連動)
                if filter_grade == "全部 (All)":
                    filtered_qs_by_grade = questions
                else:
                    filtered_qs_by_grade = [q for q in questions if q.get('grade') == filter_grade]

                all_folders = sorted(list(set(q.get('folder', '未分類') for q in filtered_qs_by_grade)))
                filter_folder = c_f2.selectbox("篩選主課題", ["全部 (All)"] + all_folders)

                # [Level 3] 子課題篩選 (根據課題連動)
                if filter_folder == "全部 (All)":
                    filtered_qs_by_folder = filtered_qs_by_grade
                else:
                    filtered_qs_by_folder = [q for q in filtered_qs_by_grade if q.get('folder') == filter_folder]

                all_subs = sorted(list(set(q.get('sub_topic', 'General') for q in filtered_qs_by_folder)))
                filter_sub = c_f3.selectbox("篩選子課題", ["全部 (All)"] + all_subs)

                st.markdown("---")

                # ---------------------------------------------------------
                # 2. 顯示過濾後的題目列表
                # ---------------------------------------------------------
                # 我們需要保留原始 index (i)，以便正確執行編輯和刪除
                display_list = []
                for i, q in enumerate(questions):
                    # 執行過濾邏輯
                    if filter_grade != "全部 (All)" and q.get('grade') != filter_grade: continue
                    if filter_folder != "全部 (All)" and q.get('folder') != filter_folder: continue
                    if filter_sub != "全部 (All)" and q.get('sub_topic') != filter_sub: continue
                    display_list.append((i, q))

                st.caption(f"共找到 {len(display_list)} 題")

                if not display_list:
                    st.warning("查無符合條件的題目。")
                else:
                    for i, q in display_list:
                        # 題目摘要 (顯示在未展開的狀態)
                        preview_text = q.get('q_text', '')[:40].replace("\n", " ")
                        expander_title = f"【{q.get('grade')}】 {q.get('folder')} - Q.{q.get('q_number', 'No ID')}: {preview_text}..."

                        with st.expander(expander_title):
                            # --- 預覽卡片區域 ---
                            st.markdown(f"### 題目預覽 (ID: {i})")

                            # 1. 題目與圖片
                            c_q_view, c_act = st.columns([3, 1])
                            with c_q_view:
                                st.markdown(f"**題目內容：**")
                                st.info(q.get('q_text'))

                                # 顯示題目圖片
                                main_img_path = get_img_path(q.get('img_url'))
                                if main_img_path:
                                    st.image(main_img_path, caption="題目附圖")

                            # 2. 操作按鈕 (放在右側)
                            with c_act:
                                st.markdown("##### ⚙️ 操作")
                                if st.button("✏️ 編輯此題", key=f"btn_edit_list_{i}", use_container_width=True):
                                    load_question_into_editor(i, q)
                                    safe_rerun()

                                st.markdown("") # 間隔
                                if st.button("🗑️ 刪除此題", key=f"btn_del_list_{i}", type="primary", use_container_width=True):
                                    delete_question_callback(i)
                                    safe_rerun()

                            st.markdown("---")

                            # 3. 選項與正確答案展示
                            st.markdown("**選項內容：**")
                            opt_imgs = q.get('option_imgs', {})
                            correct = q.get('correct_option', '')

                            c_opt_1, c_opt_2 = st.columns(2)

                            def show_option_preview(col, label, text, img_key, is_correct):
                                bg_color = "#D4EDDA" if is_correct else "#F8F9FA"
                                border_color = "#28A745" if is_correct else "#E0E0E0"
                                icon = "✅" if is_correct else "⬜"

                                with col:
                                    st.markdown(
                                        f"""
                                        <div style="background-color:{bg_color}; padding:10px; border-radius:8px; border:1px solid {border_color}; margin-bottom:10px;">
                                            <strong>{label}. {icon}</strong> {text}
                                        </div>
                                        """, unsafe_allow_html=True
                                    )
                                    # 顯示選項圖片
                                    o_path = get_img_path(opt_imgs.get(img_key))
                                    if o_path:
                                        st.image(o_path, width=150)

                            show_option_preview(c_opt_1, "A", q['options']['A'], "A", correct=="A")
                            show_option_preview(c_opt_2, "B", q['options']['B'], "B", correct=="B")
                            show_option_preview(c_opt_1, "C", q['options']['C'], "C", correct=="C")
                            show_option_preview(c_opt_2, "D", q['options']['D'], "D", correct=="D")

                            # 顯示正確答案提示
                            st.caption(f"📝 正確答案設定為： **{correct}**")