# 🎯 人脸识别考勤系统

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-3.x-green?logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/OpenCV-4.8+-red?logo=opencv&logoColor=white" alt="OpenCV">
  <img src="https://img.shields.io/badge/License-Learning--Only-yellow" alt="License">
</p>

基于 **Python + OpenCV + Flask** 的人脸识别考勤系统，支持用户注册、人脸采集、实时人脸识别、数据统计等功能。采用多算法融合的识别策略（SSIM + 归一化互相关 + 直方图相关），识别准确率高。

---

## ✨ 功能特性

### 👤 用户功能
| 功能 | 说明 |
|------|------|
| 📝 注册 | 填写个人信息，上传照片或摄像头拍摄，系统自动检测人脸 |
| 🔐 登录 | 用户名密码认证，支持 7 天持久会话 |
| 📷 人脸识别 | 摄像头实时采集，多算法融合比对，快速识别身份 |
| 📋 识别记录 | 查看个人识别历史，支持分页浏览 |
| 📊 数据统计 | 今日/本周/本月/累计识别次数 + 30 天趋势图表 |

### 🛡️ 管理员功能
| 功能 | 说明 |
|------|------|
| 👥 用户管理 | 查看所有用户、启用/禁用/删除账号 |
| 🔍 记录查询 | 按日期范围查询所有识别记录，支持分页 |
| 📈 统计概览 | 每用户识别次数统计（日/周/月/总计） |
| 📉 趋势分析 | 90 天识别趋势柱状图 |

---

## 🏗️ 技术架构

```
face-recognition-system/
├── app.py                      # Flask 主应用入口
├── requirements.txt            # Python 依赖清单
├── install.bat                 # Windows 一键安装脚本
├── start.bat                   # Windows 一键启动脚本
├── backend/
│   ├── config.py               # 系统配置（密钥、路径、阈值）
│   ├── models.py               # SQLite 数据库模型（用户、记录）
│   └── face_utils.py           # 人脸识别核心（检测、增强、比对）
└── frontend/
    ├── templates/
    │   └── index.html          # 单页应用 HTML 模板
    └── static/
        ├── css/style.css       # 响应式样式
        └── js/main.js          # 前端交互逻辑（摄像头、API 调用）
```

---

## 🔧 技术栈

| 组件 | 技术 | 用途 |
|------|------|------|
| 后端框架 | Flask 3.x | Web 服务、API 接口、会话管理 |
| 人脸识别 | OpenCV 4.8+ | Haar Cascade 人脸检测 + CLAHE 预处理 |
| 人脸比对 | SSIM + NCC + 直方图 | 多算法加权融合（50% / 35% / 15%） |
| 数据增强 | NumPy + Pillow | 亮度、旋转、翻转、缩放等 12 种变换 |
| 数据库 | SQLite | 用户信息、识别记录存储 |
| 前端 | HTML / CSS / JavaScript | 响应式单页应用 |
| 图表 | Chart.js 4.4 | 数据可视化趋势图 |

---

## 🚀 快速开始

### 环境要求

- **操作系统**：Windows 10 / 11
- **Python**：3.8 或更高版本
- **硬件**：摄像头（用于人脸识别和拍照注册）

### 安装步骤

```bash
# 1. 克隆仓库
git clone https://github.com/your-username/face-recognition-system.git
cd face-recognition-system

# 2. 安装依赖（方式一：运行安装脚本）
install.bat

# 2. 安装依赖（方式二：手动安装）
pip install -r requirements.txt

# 3. 启动系统
python app.py
```

启动后浏览器自动打开 **http://127.0.0.1:5000**

### 默认管理员账号

| 角色 | 用户名 | 密码 |
|------|--------|------|
| 管理员 | `admin` | `admin123` |

> ⚠️ 首次使用后请立即修改默认密码

---

## 📖 使用指南

### 注册流程
1. 点击 **「注册」** 按钮
2. 填写用户名、密码、学号/工号、身份证号
3. 上传清晰正面照片，或勾选「使用摄像头拍摄」
4. 系统自动检测人脸并注册

### 识别流程
1. 使用注册的账号 **登录**
2. 点击 **「开始识别」**
3. 将面部对准摄像头，确保光线充足
4. 点击拍照按钮，系统自动比对识别
5. 查看识别结果

### 管理员操作
1. 使用管理员账号登录
2. 点击导航栏 **「管理」**
3. 在三个标签页中切换：用户管理 / 识别记录 / 统计概览

---

## 🔬 人脸识别原理

```
摄像头采集 → 灰度转换 → CLAHE 增强 → Haar Cascade 检测
    ↓
人脸裁剪 → 100×100 归一化 → 数据增强（12 种变换）
    ↓
与数据库比对 → SSIM(50%) + NCC(35%) + 直方图(15%)
    ↓
取 Top-3 平均分 → 超过阈值 → 识别成功
```

**数据增强策略**（注册时自动生成）：
- 亮度调节（±20、±40）
- 轻微旋转（±5°、±10°）
- 水平翻转
- 缩放变化（0.9x、1.1x）

---

## ❓ 常见问题

<details>
<summary><b>Q: 安装依赖失败？</b></summary>

检查网络连接，或使用国内镜像源：
```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```
</details>

<details>
<summary><b>Q: 摄像头无法使用？</b></summary>

- 检查摄像头是否被其他程序占用
- 确保浏览器允许访问摄像头权限
- 尝试更换 USB 端口
</details>

<details>
<summary><b>Q: 识别不准确？</b></summary>

- 注册时使用清晰的正面照片
- 确保光线充足，面部无遮挡
- 可多次注册不同角度的照片以提高准确率
</details>

<details>
<summary><b>Q: 端口 5000 被占用？</b></summary>

修改 `app.py` 最后一行的端口号：
```python
app.run(host='127.0.0.1', port=8080)
```
</details>

---

## 📦 依赖说明

```
flask>=3.0.0          # Web 框架
flask-cors>=4.0.0     # 跨域支持
opencv-python>=4.8.0  # 人脸检测
opencv-contrib-python>=4.8.0  # OpenCV 扩展
numpy>=1.24.0         # 数值计算
Pillow>=10.0.0        # 图像处理
werkzeug>=3.0.0       # 密码哈希
```

---

## 📄 许可证

本项目仅供学习和研究使用。

---

<p align="center">
  ⭐ 如果这个项目对你有帮助，请给个 Star 支持一下！
</p>
