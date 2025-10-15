# LINE Bot 快速部署指南

本指南將帶你一步步完成 LINE Bot 的建立與部署，即使是第一次接觸也能輕鬆上手。

## 📋 前置準備

在開始之前，請確認你已經：

- [ ] 擁有 LINE 帳號
- [ ] 擁有 GitHub 帳號
- [ ] 擁有電子郵件信箱（用於註冊 Render）

## 步驟一：建立 LINE Bot Channel

### 1.1 註冊 LINE Developers

1. 前往 [LINE Developers Console](https://developers.line.biz/console/)
2. 使用你的 LINE 帳號登入
3. 如果是第一次使用，需要同意服務條款

### 1.2 建立 Provider

1. 點擊「Create」按鈕
2. 選擇「Create a new provider」
3. 輸入 Provider 名稱（例如：「營區工務所」）
4. 點擊「Create」

### 1.3 建立 Messaging API Channel

1. 在 Provider 頁面，點擊「Create a Messaging API channel」
2. 填寫以下資訊：
   - **Channel name**：LINE Bot 的名稱（例如：「工務所小幫手」）
   - **Channel description**：簡短描述（例如：「協助營區工務所日常作業」）
   - **Category**：選擇「Productivity」或其他適合的分類
   - **Subcategory**：選擇適合的子分類
3. 上傳圖示（選填，可以之後再設定）
4. 同意服務條款
5. 點擊「Create」

### 1.4 取得 Channel Access Token 和 Channel Secret

1. 進入剛建立的 Channel
2. 點擊「Messaging API」頁籤
3. 找到「Channel access token」區塊
   - 點擊「Issue」按鈕產生 Token
   - **複製並保存這個 Token**（之後會用到）
4. 點擊「Basic settings」頁籤
5. 找到「Channel secret」
   - **複製並保存這個 Secret**（之後會用到）

### 1.5 關閉自動回覆功能

1. 在「Messaging API」頁籤
2. 找到「LINE Official Account features」區塊
3. 點擊「Edit」（會開啟 LINE Official Account Manager）
4. 在左側選單找到「回應設定」
5. 關閉「自動回應訊息」
6. 可以選擇保留或關閉「加入好友的歡迎訊息」

## 步驟二：上傳程式碼到 GitHub

### 2.1 建立 GitHub 儲存庫

1. 登入 [GitHub](https://github.com/)
2. 點擊右上角的「+」→「New repository」
3. 填寫資訊：
   - **Repository name**：`line-bot-helper`（或其他你喜歡的名稱）
   - **Description**：「營區工務所 LINE Bot」
   - **Visibility**：選擇「Public」或「Private」
4. **不要**勾選「Initialize this repository with a README」
5. 點擊「Create repository」

### 2.2 上傳程式碼

你有兩種方式上傳程式碼：

#### 方式 A：使用 GitHub 網頁介面（簡單）

1. 在新建立的儲存庫頁面，點擊「uploading an existing file」
2. 將以下檔案拖曳到上傳區域：
   - `app.py`
   - `requirements.txt`
   - `.gitignore`
   - `README.md`
   - `render.yaml`
   - `.env.example`
   - `DEPLOYMENT_GUIDE.md`
3. 在下方輸入 Commit message：「Initial commit」
4. 點擊「Commit changes」

#### 方式 B：使用 Git 指令（進階）

如果你熟悉 Git，可以使用以下指令：

```bash
cd line_bot_project
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/你的帳號/line-bot-helper.git
git push -u origin main
```

## 步驟三：部署到 Render.com

### 3.1 註冊 Render

1. 前往 [Render](https://render.com/)
2. 點擊「Get Started」
3. 選擇「Sign up with GitHub」（建議使用 GitHub 登入）
4. 授權 Render 存取你的 GitHub

### 3.2 建立 Web Service

1. 登入後，點擊「New +」→「Web Service」
2. 選擇「Build and deploy from a Git repository」
3. 點擊「Next」
4. 連接你的 GitHub 帳號（如果還沒連接）
5. 在儲存庫列表中找到 `line-bot-helper`
6. 點擊「Connect」

### 3.3 設定部署參數

1. 填寫以下資訊：
   - **Name**：`line-bot-helper`（或其他名稱，這會成為網址的一部分）
   - **Region**：選擇「Singapore」（離台灣最近）
   - **Branch**：`main`
   - **Root Directory**：留空
   - **Environment**：`Python 3`
   - **Build Command**：`pip install -r requirements.txt`
   - **Start Command**：`gunicorn app:app`

2. 選擇「Instance Type」：
   - 選擇「Free」（免費方案）

3. 點擊「Advanced」展開進階設定

4. 在「Environment Variables」區塊，點擊「Add Environment Variable」
   
   新增以下三個環境變數：

   **變數 1：**
   - Key: `LINE_CHANNEL_ACCESS_TOKEN`
   - Value: 貼上你在步驟一取得的 Channel Access Token

   **變數 2：**
   - Key: `LINE_CHANNEL_SECRET`
   - Value: 貼上你在步驟一取得的 Channel Secret

   **變數 3：**
   - Key: `ADMIN_USER_IDS`
   - Value: 先留空（之後會設定）

5. 點擊「Create Web Service」

### 3.4 等待部署完成

1. Render 會開始建置和部署你的應用
2. 這個過程大約需要 3-5 分鐘
3. 當狀態顯示「Live」時，表示部署成功
4. **複製你的應用網址**（例如：`https://line-bot-helper-xxxx.onrender.com`）

## 步驟四：設定 Webhook URL

### 4.1 設定 LINE Webhook

1. 回到 [LINE Developers Console](https://developers.line.biz/console/)
2. 進入你的 Messaging API Channel
3. 點擊「Messaging API」頁籤
4. 找到「Webhook settings」區塊
5. 點擊「Webhook URL」的「Edit」
6. 輸入：`https://你的應用網址.onrender.com/webhook`
   - 例如：`https://line-bot-helper-xxxx.onrender.com/webhook`
   - **注意：網址結尾要加上 `/webhook`**
7. 點擊「Update」
8. 點擊「Verify」按鈕測試連線
9. 如果顯示「Success」，表示設定成功！
10. 確認「Use webhook」開關是開啟的（綠色）

## 步驟五：測試 LINE Bot

### 5.1 加入 LINE Bot 為好友

1. 在 LINE Developers Console 的「Messaging API」頁籤
2. 找到「QR code」區塊
3. 用手機 LINE 掃描 QR Code
4. 加入 LINE Bot 為好友

### 5.2 測試基本功能

傳送以下訊息測試：

1. 傳送「說明」→ 應該會收到功能說明
2. 傳送「訂便當」→ 應該會顯示訂購成功
3. 傳送「便當統計」→ 應該會顯示目前訂購名單
4. 傳送「取消便當」→ 應該會顯示取消成功

如果都正常運作，恭喜你！LINE Bot 已經成功部署了！🎉

## 步驟六：設定管理員權限（選填）

如果你想要能夠清除所有便當訂單，需要設定管理員權限：

### 6.1 取得你的 User ID

1. 傳送任意訊息給 LINE Bot
2. 前往 Render Dashboard
3. 點擊你的 Web Service
4. 點擊「Logs」頁籤
5. 在 Log 中找到類似這樣的內容：
   ```
   Request body: {"events":[{"source":{"userId":"U1234567890abcdef"},...
   ```
6. 複製 `userId` 的值（例如：`U1234567890abcdef`）

### 6.2 更新環境變數

1. 在 Render Dashboard，點擊「Environment」頁籤
2. 找到 `ADMIN_USER_IDS` 變數
3. 點擊「Edit」
4. 貼上你的 User ID
5. 如果有多個管理員，用逗號分隔（例如：`U123...,U456...`）
6. 點擊「Save Changes」
7. 服務會自動重新部署

### 6.3 測試管理員功能

1. 傳送「訂便當」建立一些訂單
2. 傳送「清除便當」
3. 應該會顯示清除成功的訊息

## 🎯 完成！

你的 LINE Bot 現在已經完全設定好了！

## ⚠️ 重要提醒

### Render 免費方案限制

1. **閒置休眠**：
   - 15 分鐘沒有流量會自動休眠
   - 下次使用時需要等待約 1 分鐘喚醒
   - 早上第一次使用可能會比較慢

2. **資料不持久**：
   - 目前便當訂單儲存在記憶體中
   - 服務重啟後資料會清空
   - 建議每天結束後清除訂單

3. **每月時數限制**：
   - 免費方案提供 750 小時/月
   - 一般使用綽綽有餘

### 建議使用方式

1. **每日流程**：
   - 早上 9:00 開始接受訂便當
   - 中午 11:00 截止並統計
   - 下午下班前清除訂單

2. **避免休眠**：
   - 如果擔心早上喚醒太慢
   - 可以在 8:50 先傳一則訊息喚醒服務

## 🆘 常見問題

### Q1: Webhook 驗證失敗怎麼辦？

**A:** 檢查以下項目：
- Render 服務是否顯示「Live」狀態
- Webhook URL 是否正確（要加 `/webhook`）
- 環境變數是否正確設定
- 查看 Render Logs 是否有錯誤訊息

### Q2: LINE Bot 沒有回應？

**A:** 檢查以下項目：
- 確認「自動回應訊息」已關閉
- 確認「Use webhook」已開啟
- 查看 Render Logs 確認是否收到請求
- 確認環境變數設定正確

### Q3: 如何更新程式碼？

**A:** 
1. 在 GitHub 上更新檔案
2. Render 會自動偵測並重新部署
3. 或在 Render Dashboard 手動點擊「Manual Deploy」

### Q4: 如何查看錯誤訊息？

**A:**
1. 前往 Render Dashboard
2. 點擊你的 Web Service
3. 點擊「Logs」頁籤
4. 即時查看所有 Log

### Q5: 可以升級到付費方案嗎？

**A:**
可以！如果免費方案不敷使用，可以升級到 Render 的付費方案：
- 不會休眠
- 更快的回應速度
- 更多運算資源
- 最低方案約 $7 USD/月

## 📞 需要協助？

如果遇到問題，可以：
1. 查看 Render Logs 找出錯誤原因
2. 參考 `README.md` 的詳細說明
3. 聯繫專案管理員

祝你使用愉快！🚀

