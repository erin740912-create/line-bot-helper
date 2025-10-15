from flask import Flask, request, abort
import json
import os
from datetime import datetime
from collections import defaultdict

from linebot import LineBotApi, WebhookHandler
from linebot.exceptions import InvalidSignatureError
from linebot.models import (
    MessageEvent, TextMessage, TextSendMessage, ImageMessage, ImageSendMessage,
    FollowEvent, UnfollowEvent,
    QuickReply, QuickReplyButton, MessageAction
)

from report_generator import generate_report_image, generate_report_pdf

app = Flask(__name__)

# 從環境變數讀取 LINE Bot 設定
LINE_CHANNEL_ACCESS_TOKEN = os.getenv('LINE_CHANNEL_ACCESS_TOKEN', '')
LINE_CHANNEL_SECRET = os.getenv('LINE_CHANNEL_SECRET', '')
REPORT_GROUP_ID = os.getenv('REPORT_GROUP_ID', '')  # 日報表推播群組 ID

line_bot_api = LineBotApi(LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)

# 便當訂購資料儲存
lunch_orders = {}

# 專案資料儲存
# 格式：{'project_id': {'name': '專案名稱', 'status': 'active/completed', 'created_at': '時間'}}
projects = {}

# 使用者預設專案
# 格式：{'user_id': 'project_id'}
user_default_projects = {}

# 日報表資料儲存
# 格式：{'report_id': {...報表資料...}}
daily_reports = {}

# 使用者狀態管理
user_states = {}

# 管理員 User ID 列表
ADMIN_USER_IDS = os.getenv('ADMIN_USER_IDS', '').split(',')

# 日報表狀態常數
STATE_IDLE = 'IDLE'
STATE_SELECT_PROJECT = 'SELECT_PROJECT'
STATE_WEATHER = 'WEATHER'
STATE_WORK_ITEMS = 'WORK_ITEMS'
STATE_WORKER_REBAR = 'WORKER_REBAR'
STATE_WORKER_FORMWORK = 'WORKER_FORMWORK'
STATE_WORKER_ELECTRICAL = 'WORKER_ELECTRICAL'
STATE_WORKER_MASONRY = 'WORKER_MASONRY'
STATE_WORKER_OTHER = 'WORKER_OTHER'
STATE_PHOTOS = 'PHOTOS'
STATE_REMARKS_CONFIRM = 'REMARKS_CONFIRM'
STATE_REMARKS = 'REMARKS'
STATE_CONFIRM = 'CONFIRM'

# 專案管理狀態
STATE_ADD_PROJECT = 'ADD_PROJECT'
STATE_SWITCH_PROJECT = 'SWITCH_PROJECT'
STATE_SELECT_MONTHLY_PROJECT = 'SELECT_MONTHLY_PROJECT'
STATE_SELECT_REPORT_PROJECT = 'SELECT_REPORT_PROJECT'

# 工種列表
WORKER_TYPES = {
    'rebar': '鋼筋工',
    'formwork': '模板工',
    'electrical': '水電工',
    'masonry': '泥作工',
    'other': '其他'
}


@app.route("/", methods=['GET'])
def home():
    """首頁，用於確認服務是否正常運作"""
    return "LINE Bot is running!", 200


@app.route("/webhook", methods=['POST'])
def webhook():
    """接收 LINE 平台的 Webhook 事件"""
    signature = request.headers.get('X-Line-Signature', '')
    body = request.get_data(as_text=True)
    app.logger.info(f"Request body: {body}")
    
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        app.logger.error("Invalid signature.")
        abort(400)
    
    return 'OK'


@handler.add(FollowEvent)
def handle_follow(event):
    """處理使用者加入好友事件"""
    welcome_message = (
        "歡迎使用營區工務所小幫手！🎉\n\n"
        "【便當統計】\n"
        "• 訂便當 - 登記今日便當\n"
        "• 便當統計 - 查看訂購名單\n\n"
        "【專案管理】\n"
        "• 專案列表 - 查看所有專案\n"
        "• 切換專案 - 切換預設專案\n\n"
        "【日報表】\n"
        "• 日報表 - 填寫每日工地日報表\n"
        "• 查看日報表 - 查看今日日報表\n"
        "• 月報表 - 產生月報表\n"
        "• 專案報告 - 產生專案總結報告\n\n"
        "輸入「說明」查看詳細使用方式"
    )
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text=welcome_message)
    )


@handler.add(UnfollowEvent)
def handle_unfollow(event):
    """處理使用者封鎖事件"""
    app.logger.info(f"User {event.source.user_id} unfollowed")


@handler.add(MessageEvent, message=ImageMessage)
def handle_image_message(event):
    """處理圖片訊息"""
    user_id = event.source.user_id
    
    if user_id in user_states and user_states[user_id]['state'] == STATE_PHOTOS:
        message_id = event.message.id
        
        if 'photos' not in user_states[user_id]['data']:
            user_states[user_id]['data']['photos'] = []
        
        user_states[user_id]['data']['photos'].append(message_id)
        photo_count = len(user_states[user_id]['data']['photos'])
        
        reply = (
            f"✅ 已收到第 {photo_count} 張照片\n\n"
            "可以繼續上傳照片（最多3張）\n"
            "或輸入「完成」進入下一步"
        )
        
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text=reply)
        )
    else:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="收到圖片！如需填寫日報表，請先輸入「日報表」")
        )


@handler.add(MessageEvent, message=TextMessage)
def handle_text_message(event):
    """處理文字訊息"""
    user_id = event.source.user_id
    text = event.message.text.strip()
    
    try:
        profile = line_bot_api.get_profile(user_id)
        user_name = profile.display_name
    except:
        user_name = "使用者"
    
    # 檢查使用者是否在特定流程中
    if user_id in user_states and user_states[user_id]['state'] != STATE_IDLE:
        handle_state_flow(event, user_id, user_name, text)
        return
    
    # 主要功能路由
    if text in ['訂便當', '便當', '+1']:
        reply = order_lunch(user_id, user_name)
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['便當統計', '統計', '名單']:
        reply = get_lunch_statistics()
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['取消便當', '-1']:
        reply = cancel_lunch(user_id, user_name)
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['清除便當', '清空']:
        reply = clear_all_lunches(user_id)
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['專案列表', '查看專案']:
        reply = list_projects()
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['新增專案']:
        start_add_project(event, user_id)
    elif text in ['切換專案', '選擇專案']:
        start_switch_project(event, user_id)
    elif text in ['日報表', '填寫日報表', '新增日報表']:
        start_daily_report(event, user_id, user_name)
    elif text in ['查看日報表', '今日日報表']:
        view_today_report(event, user_id)
    elif text in ['月報表', '本月統計']:
        start_monthly_report(event, user_id)
    elif text in ['專案報告', '案件總結', '專案總結']:
        start_project_report(event, user_id)
    elif text in ['說明', '幫助', 'help', '?']:
        reply = get_help_message()
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    else:
        reply = (
            f"收到訊息：{text}\n\n"
            "輸入「說明」查看所有功能"
        )
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_state_flow(event, user_id, user_name, text):
    """處理狀態流程"""
    state = user_states[user_id]['state']
    
    # 允許中途取消
    if text in ['取消', '放棄']:
        user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 已取消")
        )
        return
    
    # 專案管理流程
    if state == STATE_ADD_PROJECT:
        handle_add_project(event, user_id, text)
    elif state == STATE_SWITCH_PROJECT:
        handle_switch_project(event, user_id, text)
    elif state == STATE_SELECT_MONTHLY_PROJECT:
        handle_select_monthly_project(event, user_id, text)
    elif state == STATE_SELECT_REPORT_PROJECT:
        handle_select_report_project(event, user_id, text)
    # 日報表流程
    elif state == STATE_SELECT_PROJECT:
        handle_project_selection(event, user_id, text)
    elif state == STATE_WEATHER:
        handle_weather_input(event, user_id, text)
    elif state == STATE_WORK_ITEMS:
        handle_work_items_input(event, user_id, text)
    elif state == STATE_WORKER_REBAR:
        handle_worker_input(event, user_id, text, 'rebar', STATE_WORKER_FORMWORK)
    elif state == STATE_WORKER_FORMWORK:
        handle_worker_input(event, user_id, text, 'formwork', STATE_WORKER_ELECTRICAL)
    elif state == STATE_WORKER_ELECTRICAL:
        handle_worker_input(event, user_id, text, 'electrical', STATE_WORKER_MASONRY)
    elif state == STATE_WORKER_MASONRY:
        handle_worker_input(event, user_id, text, 'masonry', STATE_WORKER_OTHER)
    elif state == STATE_WORKER_OTHER:
        handle_worker_input(event, user_id, text, 'other', STATE_PHOTOS)
    elif state == STATE_PHOTOS:
        handle_photos_input(event, user_id, text)
    elif state == STATE_REMARKS_CONFIRM:
        handle_remarks_confirm(event, user_id, text)
    elif state == STATE_REMARKS:
        handle_remarks_input(event, user_id, text)
    elif state == STATE_CONFIRM:
        handle_final_confirm(event, user_id, user_name, text)


# ===== 專案管理功能 =====

def list_projects():
    """列出所有專案"""
    if not projects:
        return "目前沒有任何專案\n管理員可輸入「新增專案」建立專案"
    
    active_projects = [p for p in projects.values() if p['status'] == 'active']
    completed_projects = [p for p in projects.values() if p['status'] == 'completed']
    
    result = "📁 專案列表\n\n"
    
    if active_projects:
        result += "【進行中】\n"
        for idx, proj in enumerate(active_projects, 1):
            result += f"{idx}. {proj['name']}\n"
        result += "\n"
    
    if completed_projects:
        result += "【已完成】\n"
        for idx, proj in enumerate(completed_projects, 1):
            result += f"{idx}. {proj['name']}\n"
    
    return result


def start_add_project(event, user_id):
    """開始新增專案"""
    if user_id not in ADMIN_USER_IDS and ADMIN_USER_IDS != ['']:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 此功能僅限管理員使用")
        )
        return
    
    user_states[user_id] = {'state': STATE_ADD_PROJECT, 'data': {}}
    
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text="請輸入新專案的名稱：")
    )


def handle_add_project(event, user_id, text):
    """處理新增專案"""
    project_id = f"proj_{len(projects) + 1}_{int(datetime.now().timestamp())}"
    projects[project_id] = {
        'name': text,
        'status': 'active',
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    # 如果使用者還沒有預設專案，自動設為預設
    if user_id not in user_default_projects:
        user_default_projects[user_id] = project_id
    
    user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
    
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text=f"✅ 已新增專案：{text}")
    )


def start_switch_project(event, user_id):
    """開始切換專案"""
    active_projects = [(pid, p) for pid, p in projects.items() if p['status'] == 'active']
    
    if not active_projects:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="目前沒有進行中的專案")
        )
        return
    
    user_states[user_id] = {'state': STATE_SWITCH_PROJECT, 'data': {'projects': active_projects}}
    
    current_project_id = user_default_projects.get(user_id)
    current_project_name = projects[current_project_id]['name'] if current_project_id in projects else "無"
    
    result = f"目前預設專案：{current_project_name}\n\n請選擇要切換的專案：\n\n"
    for idx, (pid, proj) in enumerate(active_projects, 1):
        result += f"{idx}. {proj['name']}\n"
    
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text=result)
    )


def handle_switch_project(event, user_id, text):
    """處理切換專案"""
    try:
        idx = int(text) - 1
        project_list = user_states[user_id]['data']['projects']
        
        if 0 <= idx < len(project_list):
            project_id, project = project_list[idx]
            user_default_projects[user_id] = project_id
            user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
            
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text=f"✅ 已切換到專案：{project['name']}")
            )
        else:
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text="❌ 無效的選項，請重新輸入")
            )
    except ValueError:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 請輸入數字")
        )


# ===== 日報表功能 =====

def start_daily_report(event, user_id, user_name):
    """開始填寫日報表"""
    # 檢查是否有專案
    active_projects = [(pid, p) for pid, p in projects.items() if p['status'] == 'active']
    
    if not active_projects:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="目前沒有進行中的專案\n請先建立專案")
        )
        return
    
    # 檢查今日是否已有日報表
    today = datetime.now().strftime('%Y-%m-%d')
    default_project_id = user_default_projects.get(user_id)
    
    if default_project_id:
        report_id = f"{today}_{default_project_id}_{user_id}"
        if report_id in daily_reports:
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text="⚠️ 你今天已經填寫過此專案的日報表了")
            )
            return
    
    # 初始化使用者狀態
    user_states[user_id] = {
        'state': STATE_WEATHER if default_project_id else STATE_SELECT_PROJECT,
        'data': {
            'date': today,
            'reporter_id': user_id,
            'reporter_name': user_name,
            'project_id': default_project_id,
            'workers': {}
        }
    }
    
    if default_project_id:
        # 有預設專案，直接開始填寫
        project_name = projects[default_project_id]['name']
        quick_reply = QuickReply(items=[
            QuickReplyButton(action=MessageAction(label="☀️ 晴天", text="晴天")),
            QuickReplyButton(action=MessageAction(label="☁️ 陰天", text="陰天")),
            QuickReplyButton(action=MessageAction(label="🌧️ 雨天", text="雨天")),
            QuickReplyButton(action=MessageAction(label="🌤️ 其他", text="其他"))
        ])
        
        message = TextSendMessage(
            text=f"📋 開始填寫工地日報表\n專案：{project_name}\n\n【步驟 1/8】請選擇今日天氣：",
            quick_reply=quick_reply
        )
        
        line_bot_api.reply_message(event.reply_token, message)
    else:
        # 沒有預設專案，先選擇專案
        user_states[user_id]['data']['projects'] = active_projects
        
        result = "請選擇要填寫日報表的專案：\n\n"
        for idx, (pid, proj) in enumerate(active_projects, 1):
            result += f"{idx}. {proj['name']}\n"
        
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text=result)
        )


def handle_project_selection(event, user_id, text):
    """處理專案選擇"""
    try:
        idx = int(text) - 1
        project_list = user_states[user_id]['data']['projects']
        
        if 0 <= idx < len(project_list):
            project_id, project = project_list[idx]
            user_states[user_id]['data']['project_id'] = project_id
            user_states[user_id]['state'] = STATE_WEATHER
            
            quick_reply = QuickReply(items=[
                QuickReplyButton(action=MessageAction(label="☀️ 晴天", text="晴天")),
                QuickReplyButton(action=MessageAction(label="☁️ 陰天", text="陰天")),
                QuickReplyButton(action=MessageAction(label="🌧️ 雨天", text="雨天")),
                QuickReplyButton(action=MessageAction(label="🌤️ 其他", text="其他"))
            ])
            
            message = TextSendMessage(
                text=f"✅ 專案：{project['name']}\n\n【步驟 1/8】請選擇今日天氣：",
                quick_reply=quick_reply
            )
            
            line_bot_api.reply_message(event.reply_token, message)
        else:
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text="❌ 無效的選項")
            )
    except ValueError:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 請輸入數字")
        )


def handle_weather_input(event, user_id, text):
    """處理天氣輸入"""
    user_states[user_id]['data']['weather'] = text
    user_states[user_id]['state'] = STATE_WORK_ITEMS
    
    reply = (
        f"✅ 天氣：{text}\n\n"
        "【步驟 2/8】請輸入今日工作項目：\n"
        "（例如：鋼筋綁紮、模板組立）"
    )
    
    line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_work_items_input(event, user_id, text):
    """處理工作項目輸入"""
    user_states[user_id]['data']['work_items'] = text
    user_states[user_id]['state'] = STATE_WORKER_REBAR
    
    reply = (
        f"✅ 工作項目：{text}\n\n"
        "【步驟 3/8】請輸入鋼筋工人數：\n"
        "（請輸入數字，沒有請輸入 0）"
    )
    
    line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_worker_input(event, user_id, text, worker_type, next_state):
    """處理工種人數輸入"""
    try:
        count = int(text)
        if count < 0:
            raise ValueError
        
        user_states[user_id]['data']['workers'][worker_type] = count
        user_states[user_id]['state'] = next_state
        
        # 根據下一個狀態決定提示訊息
        step_info = {
            STATE_WORKER_FORMWORK: ("4/8", "模板工"),
            STATE_WORKER_ELECTRICAL: ("5/8", "水電工"),
            STATE_WORKER_MASONRY: ("6/8", "泥作工"),
            STATE_WORKER_OTHER: ("7/8", "其他工種"),
            STATE_PHOTOS: ("8/8", None)
        }
        
        if next_state == STATE_PHOTOS:
            reply = (
                f"✅ {WORKER_TYPES[worker_type]}：{count} 人\n\n"
                f"【步驟 8/8】請上傳施工照片：\n"
                "• 可上傳 1-3 張照片\n"
                "• 上傳完成後輸入「完成」\n"
                "• 或輸入「跳過」略過此步驟"
            )
        else:
            step, next_worker = step_info[next_state]
            reply = (
                f"✅ {WORKER_TYPES[worker_type]}：{count} 人\n\n"
                f"【步驟 {step}】請輸入{next_worker}人數：\n"
                "（請輸入數字，沒有請輸入 0）"
            )
        
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    except ValueError:
        reply = "❌ 請輸入有效的數字（例如：5 或 0）"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_photos_input(event, user_id, text):
    """處理照片上傳完成"""
    if text in ['完成', 'ok', 'OK']:
        photo_count = len(user_states[user_id]['data'].get('photos', []))
        
        if photo_count == 0:
            reply = "⚠️ 尚未上傳任何照片\n請至少上傳 1 張照片，或輸入「跳過」略過此步驟"
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
            return
        
        user_states[user_id]['state'] = STATE_REMARKS_CONFIRM
        
        quick_reply = QuickReply(items=[
            QuickReplyButton(action=MessageAction(label="✅ 是", text="是")),
            QuickReplyButton(action=MessageAction(label="❌ 否", text="否"))
        ])
        
        message = TextSendMessage(
            text=f"✅ 已上傳 {photo_count} 張照片\n\n是否需要填寫備註？",
            quick_reply=quick_reply
        )
        
        line_bot_api.reply_message(event.reply_token, message)
    elif text in ['跳過']:
        user_states[user_id]['data']['photos'] = []
        user_states[user_id]['state'] = STATE_REMARKS_CONFIRM
        
        quick_reply = QuickReply(items=[
            QuickReplyButton(action=MessageAction(label="✅ 是", text="是")),
            QuickReplyButton(action=MessageAction(label="❌ 否", text="否"))
        ])
        
        message = TextSendMessage(
            text="⚠️ 已跳過照片上傳\n\n是否需要填寫備註？",
            quick_reply=quick_reply
        )
        
        line_bot_api.reply_message(event.reply_token, message)
    else:
        reply = "請上傳照片，或輸入「完成」/「跳過」"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_remarks_confirm(event, user_id, text):
    """處理是否填寫備註的確認"""
    if text in ['是', 'yes', 'Yes', 'YES', 'y', 'Y']:
        user_states[user_id]['state'] = STATE_REMARKS
        reply = "請輸入備註內容："
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['否', 'no', 'No', 'NO', 'n', 'N']:
        user_states[user_id]['data']['remarks'] = ''
        show_report_preview(event, user_id)
    else:
        reply = "請回答「是」或「否」"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def handle_remarks_input(event, user_id, text):
    """處理備註輸入"""
    user_states[user_id]['data']['remarks'] = text
    show_report_preview(event, user_id)


def show_report_preview(event, user_id):
    """顯示日報表預覽並確認"""
    data = user_states[user_id]['data']
    user_states[user_id]['state'] = STATE_CONFIRM
    
    date_obj = datetime.strptime(data['date'], '%Y-%m-%d')
    date_str = date_obj.strftime('%Y年%m月%d日')
    
    weather_icons = {
        '晴天': '☀️',
        '陰天': '☁️',
        '雨天': '🌧️',
        '其他': '🌤️'
    }
    weather_icon = weather_icons.get(data['weather'], '🌤️')
    
    project_name = projects[data['project_id']]['name']
    
    total_workers = sum(data['workers'].values())
    
    preview = (
        "📋 工地日報表預覽\n"
        "═══════════════\n"
        f"專案：{project_name}\n"
        f"日期：{date_str}\n"
        f"天氣：{weather_icon} {data['weather']}\n"
        f"填寫人：{data['reporter_name']}\n\n"
        f"【工作項目】\n{data['work_items']}\n\n"
        f"【施工人數】總計 {total_workers} 人\n"
    )
    
    for worker_type, count in data['workers'].items():
        if count > 0:
            preview += f"• {WORKER_TYPES[worker_type]}：{count} 人\n"
    
    preview += "\n"
    
    photo_count = len(data.get('photos', []))
    if photo_count > 0:
        preview += f"【施工照片】\n{photo_count} 張\n\n"
    
    if data.get('remarks'):
        preview += f"【備註】\n{data['remarks']}\n\n"
    
    preview += "═══════════════\n請確認以上資料是否正確？"
    
    quick_reply = QuickReply(items=[
        QuickReplyButton(action=MessageAction(label="✅ 確認送出", text="確認")),
        QuickReplyButton(action=MessageAction(label="❌ 取消", text="取消"))
    ])
    
    message = TextSendMessage(text=preview, quick_reply=quick_reply)
    line_bot_api.reply_message(event.reply_token, message)


def handle_final_confirm(event, user_id, user_name, text):
    """處理最終確認"""
    if text in ['確認', '確定', 'yes', 'Yes', 'YES']:
        data = user_states[user_id]['data']
        data['created_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        report_id = f"{data['date']}_{data['project_id']}_{user_id}"
        daily_reports[report_id] = data
        
        # 重置使用者狀態
        user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
        
        # 產生圖片
        try:
            img_buffer = generate_report_image(data)
            
            # 上傳圖片到 LINE (需要先上傳到外部伺服器，這裡暫時只回覆文字)
            reply = (
                "✅ 日報表已成功送出！\n\n"
                f"建立時間：{data['created_at']}\n"
                "輸入「查看日報表」可隨時查看"
            )
            
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
            
            # 如果有設定群組 ID，推播到群組
            if REPORT_GROUP_ID:
                try:
                    project_name = projects[data['project_id']]['name']
                    group_message = f"📋 {project_name} - 今日日報表\n填寫人：{user_name}"
                    line_bot_api.push_message(REPORT_GROUP_ID, TextSendMessage(text=group_message))
                except:
                    pass
        except Exception as e:
            app.logger.error(f"Error generating report image: {e}")
            reply = (
                "✅ 日報表已成功送出！\n\n"
                f"建立時間：{data['created_at']}"
            )
            line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    elif text in ['取消', '放棄']:
        user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
        reply = "❌ 已取消送出，日報表未儲存"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))
    else:
        reply = "請回答「確認」或「取消」"
        line_bot_api.reply_message(event.reply_token, TextSendMessage(text=reply))


def view_today_report(event, user_id):
    """查看今日日報表"""
    today = datetime.now().strftime('%Y-%m-%d')
    default_project_id = user_default_projects.get(user_id)
    
    if not default_project_id:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="請先設定預設專案")
        )
        return
    
    report_id = f"{today}_{default_project_id}_{user_id}"
    
    if report_id not in daily_reports:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="今日尚未填寫日報表")
        )
        return
    
    data = daily_reports[report_id]
    
    date_obj = datetime.strptime(data['date'], '%Y-%m-%d')
    date_str = date_obj.strftime('%Y年%m月%d日')
    
    weather_icons = {
        '晴天': '☀️',
        '陰天': '☁️',
        '雨天': '🌧️',
        '其他': '🌤️'
    }
    weather_icon = weather_icons.get(data['weather'], '🌤️')
    
    project_name = projects[data['project_id']]['name']
    total_workers = sum(data['workers'].values())
    
    result = (
        "📋 工地日報表\n"
        "═══════════════\n"
        f"專案：{project_name}\n"
        f"日期：{date_str}\n"
        f"天氣：{weather_icon} {data['weather']}\n"
        f"填寫人：{data['reporter_name']}\n\n"
        f"【工作項目】\n{data['work_items']}\n\n"
        f"【施工人數】總計 {total_workers} 人\n"
    )
    
    for worker_type, count in data['workers'].items():
        if count > 0:
            result += f"• {WORKER_TYPES[worker_type]}：{count} 人\n"
    
    result += "\n"
    
    photo_count = len(data.get('photos', []))
    if photo_count > 0:
        result += f"【施工照片】\n{photo_count} 張\n\n"
    
    if data.get('remarks'):
        result += f"【備註】\n{data['remarks']}\n\n"
    
    result += f"═══════════════\n建立時間：{data['created_at']}"
    
    line_bot_api.reply_message(event.reply_token, TextSendMessage(text=result))


# ===== 月報表功能 =====

def start_monthly_report(event, user_id):
    """開始產生月報表"""
    active_projects = [(pid, p) for pid, p in projects.items() if p['status'] == 'active']
    
    if not active_projects:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="目前沒有進行中的專案")
        )
        return
    
    user_states[user_id] = {'state': STATE_SELECT_MONTHLY_PROJECT, 'data': {'projects': active_projects}}
    
    result = "請選擇要產生月報表的專案：\n\n"
    for idx, (pid, proj) in enumerate(active_projects, 1):
        result += f"{idx}. {proj['name']}\n"
    
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text=result)
    )


def handle_select_monthly_project(event, user_id, text):
    """處理月報表專案選擇"""
    try:
        idx = int(text) - 1
        project_list = user_states[user_id]['data']['projects']
        
        if 0 <= idx < len(project_list):
            project_id, project = project_list[idx]
            user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
            
            # 產生月報表
            monthly_report = generate_monthly_report(project_id)
            
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text=monthly_report)
            )
        else:
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text="❌ 無效的選項")
            )
    except ValueError:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 請輸入數字")
        )


def generate_monthly_report(project_id):
    """產生月報表"""
    current_month = datetime.now().strftime('%Y-%m')
    project_name = projects[project_id]['name']
    
    # 篩選本月的日報表
    month_reports = [
        r for r in daily_reports.values()
        if r['project_id'] == project_id and r['date'].startswith(current_month)
    ]
    
    if not month_reports:
        return f"專案「{project_name}」本月尚無日報表記錄"
    
    # 統計工數
    worker_stats = defaultdict(int)
    weather_stats = defaultdict(int)
    total_days = len(month_reports)
    
    for report in month_reports:
        for worker_type, count in report['workers'].items():
            worker_stats[worker_type] += count
        weather_stats[report['weather']] += 1
    
    # 格式化月份
    month_obj = datetime.strptime(current_month, '%Y-%m')
    month_str = month_obj.strftime('%Y年%m月')
    
    result = (
        f"📊 {month_str}月報表\n"
        f"專案：{project_name}\n"
        "═══════════════\n\n"
        f"【施工天數】\n{total_days} 天\n\n"
        "【工數統計】\n"
    )
    
    for worker_type, total in worker_stats.items():
        if total > 0:
            result += f"• {WORKER_TYPES[worker_type]}：{total} 人次\n"
    
    result += "\n【天氣統計】\n"
    for weather, count in weather_stats.items():
        result += f"• {weather}：{count} 天\n"
    
    result += f"\n═══════════════\n產生時間：{datetime.now().strftime('%Y-%m-%d %H:%M')}"
    
    return result


# ===== 專案報告功能 =====

def start_project_report(event, user_id):
    """開始產生專案報告"""
    all_projects = [(pid, p) for pid, p in projects.items()]
    
    if not all_projects:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="目前沒有任何專案")
        )
        return
    
    user_states[user_id] = {'state': STATE_SELECT_REPORT_PROJECT, 'data': {'projects': all_projects}}
    
    result = "請選擇要產生專案報告的專案：\n\n"
    for idx, (pid, proj) in enumerate(all_projects, 1):
        status_icon = "🟢" if proj['status'] == 'active' else "⚪"
        result += f"{idx}. {status_icon} {proj['name']}\n"
    
    line_bot_api.reply_message(
        event.reply_token,
        TextSendMessage(text=result)
    )


def handle_select_report_project(event, user_id, text):
    """處理專案報告專案選擇"""
    try:
        idx = int(text) - 1
        project_list = user_states[user_id]['data']['projects']
        
        if 0 <= idx < len(project_list):
            project_id, project = project_list[idx]
            user_states[user_id] = {'state': STATE_IDLE, 'data': {}}
            
            # 產生專案報告
            project_report = generate_project_report(project_id)
            
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text=project_report)
            )
        else:
            line_bot_api.reply_message(
                event.reply_token,
                TextSendMessage(text="❌ 無效的選項")
            )
    except ValueError:
        line_bot_api.reply_message(
            event.reply_token,
            TextSendMessage(text="❌ 請輸入數字")
        )


def generate_project_report(project_id):
    """產生專案報告"""
    project = projects[project_id]
    project_name = project['name']
    
    # 篩選該專案的所有日報表
    project_reports = [
        r for r in daily_reports.values()
        if r['project_id'] == project_id
    ]
    
    if not project_reports:
        return f"專案「{project_name}」尚無日報表記錄"
    
    # 統計工數
    worker_stats = defaultdict(int)
    weather_stats = defaultdict(int)
    total_days = len(project_reports)
    
    # 取得日期範圍
    dates = [r['date'] for r in project_reports]
    start_date = min(dates)
    end_date = max(dates)
    
    for report in project_reports:
        for worker_type, count in report['workers'].items():
            worker_stats[worker_type] += count
        weather_stats[report['weather']] += 1
    
    # 格式化日期
    start_date_obj = datetime.strptime(start_date, '%Y-%m-%d')
    end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
    start_str = start_date_obj.strftime('%Y年%m月%d日')
    end_str = end_date_obj.strftime('%Y年%m月%d日')
    
    status_text = "進行中" if project['status'] == 'active' else "已完成"
    
    result = (
        f"📈 專案總結報告\n"
        f"專案：{project_name}\n"
        f"狀態：{status_text}\n"
        "═══════════════\n\n"
        f"【施工期間】\n{start_str} ~ {end_str}\n\n"
        f"【施工天數】\n{total_days} 天\n\n"
        "【總工數統計】\n"
    )
    
    total_workers = sum(worker_stats.values())
    result += f"總計：{total_workers} 人次\n\n"
    
    for worker_type, total in worker_stats.items():
        if total > 0:
            percentage = (total / total_workers * 100) if total_workers > 0 else 0
            result += f"• {WORKER_TYPES[worker_type]}：{total} 人次 ({percentage:.1f}%)\n"
    
    result += "\n【天氣統計】\n"
    for weather, count in weather_stats.items():
        percentage = (count / total_days * 100) if total_days > 0 else 0
        result += f"• {weather}：{count} 天 ({percentage:.1f}%)\n"
    
    result += f"\n═══════════════\n產生時間：{datetime.now().strftime('%Y-%m-%d %H:%M')}"
    
    return result


# ===== 便當功能 =====

def order_lunch(user_id, user_name):
    """訂便當功能"""
    if user_id in lunch_orders:
        return f"{user_name}，你已經訂過便當了喔！"
    
    lunch_orders[user_id] = {
        'name': user_name,
        'time': datetime.now().strftime('%H:%M')
    }
    
    total = len(lunch_orders)
    return f"✅ {user_name} 訂便當成功！\n訂購時間：{lunch_orders[user_id]['time']}\n目前總計：{total} 份"


def cancel_lunch(user_id, user_name):
    """取消便當功能"""
    if user_id not in lunch_orders:
        return f"{user_name}，你還沒有訂便當喔！"
    
    del lunch_orders[user_id]
    total = len(lunch_orders)
    return f"❌ {user_name} 已取消便當\n目前總計：{total} 份"


def get_lunch_statistics():
    """取得便當統計"""
    if not lunch_orders:
        return "目前還沒有人訂便當喔！"
    
    total = len(lunch_orders)
    order_list = []
    
    sorted_orders = sorted(
        lunch_orders.items(),
        key=lambda x: x[1]['time']
    )
    
    for idx, (user_id, data) in enumerate(sorted_orders, 1):
        order_list.append(f"{idx}. {data['name']} ({data['time']})")
    
    result = f"📊 便當訂購統計\n\n"
    result += f"總計：{total} 份\n"
    result += f"─────────────\n"
    result += "\n".join(order_list)
    
    return result


def clear_all_lunches(user_id):
    """清除所有便當訂單"""
    if user_id not in ADMIN_USER_IDS and ADMIN_USER_IDS != ['']:
        return "❌ 此功能僅限管理員使用"
    
    if not lunch_orders:
        return "目前沒有訂單需要清除"
    
    count = len(lunch_orders)
    lunch_orders.clear()
    return f"🗑️ 已清除所有便當訂單\n共清除 {count} 筆訂單"


def get_help_message():
    """取得說明訊息"""
    return (
        "📖 營區工務所小幫手使用說明\n\n"
        "【便當統計】\n"
        "• 訂便當 - 登記今日便當\n"
        "• 便當統計 - 查看訂購名單\n"
        "• 取消便當 - 取消訂單\n"
        "• 清除便當 - 清空訂單（管理員）\n\n"
        "【專案管理】\n"
        "• 專案列表 - 查看所有專案\n"
        "• 新增專案 - 建立新專案（管理員）\n"
        "• 切換專案 - 切換預設專案\n\n"
        "【日報表】\n"
        "• 日報表 - 填寫每日日報表\n"
        "• 查看日報表 - 查看今日日報表\n"
        "• 月報表 - 產生月報表\n"
        "• 專案報告 - 產生專案總結報告\n\n"
        "填寫過程中可隨時輸入「取消」中止"
    )


if __name__ == "__main__":
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)

