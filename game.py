from random import random
import random
from tkinter import messagebox
import cv2
import math
from HandTrackingModule import HandDetector  # 手部检测方法
import time
import autopy
import win32gui, win32process, psutil
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = cast(interface, POINTER(IAudioEndpointVolume))
volumeRange = volume.GetVolumeRange()  # (-63.5, 0.0, 0.03125)
minVol = volumeRange[0]
maxVol = volumeRange[1]

# 视频数据参数配置
wScr, hScr = autopy.screen.size()  # 返回电脑屏幕的宽和高(1920.0, 1080.0)
wCam, hCam = wScr, hScr  # 视频显示窗口的宽和高
pt1, pt2 = (100,100), (900,500)

cap = cv2.VideoCapture(0)  # 0代表自己电脑的摄像头
cap.set(3, wCam)  # 设置显示框的宽度1280
cap.set(4, hCam)  # 设置显示框的高度720

pTime = 0  # 设置第一帧开始处理的起始时间
pLocx, pLocy = 0, 0  # 上一帧时的鼠标所在位置
smooth = 5  # 自定义平滑系数，让鼠标移动平缓一些
frame = 0  # 初始化累计帧数
prev_state = [1, 1, 1, 1, 1]  # 初始化上一帧状态
current_state = [1, 1, 1, 1, 1]  # 初始化当前正状态

# 接收手部检测方法
detector = HandDetector(mode=False,  # 视频流图像
                        maxHands=1,  # 最多检测一只手
                        detectionCon=0.8,  # 最小检测置信度
                        minTrackCon=0.5)  # 最小跟踪置信度

# 定义所需函数与变量
# 定义所需变量
score = 0
xC,yC = 0,0
toggle = True  # 标志变量
circle_color = (255, 0, 255)
circle_radius = 15

# 轨迹相关变量
trail = []  # 存储食指轨迹坐标
max_trail_length = 20
collision_threshold = 10

# 游戏开始函数
def start_game():
    global xC,yC
    xC, yC = random.randint(120,880), random.randint(120,480)
# 游戏结束函数
def end_game():
    global trail,xC,yC,score,toggle,max_trail_length
    messagebox.showinfo("Game Over", "Score: " + str(score))
    trail = []
    xC,yC = 0,0
    score = 0
    toggle = True
    max_trail_length = 20


# 处理每一帧图像
while True:
    # 图片是否成功接收、img帧图像
    success, img = cap.read()
    # 翻转图像，使自身和摄像头中的自己呈镜像关系
    img = cv2.flip(img, flipCode=1)  # 1代表水平翻转，0代表竖直翻转
    # 在图像窗口上创建一个矩形框，在该区域内移动鼠标
    cv2.rectangle(img, pt1, pt2, (0, 255, 255), 5)
    # 判断当前的活动窗口的进程名字
    try:
        pid = win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())
        print("pid:", pid)
        active_window_process_name = psutil.Process(pid[-1]).name()
        print("ActiveProcess:", active_window_process_name)
    except:
        pass
    # （4）手部关键点检测
    # 传入每帧图像, 返回手部关键点的坐标信息(字典)，绘制关键点后的图像
    hands, img = detector.findHands(img, flipType=False, draw=True)  # 上面反转过了，这里就不用再翻转了
    print("hands:", hands)
    # [{'lmList': [[889, 652, 0], [807, 613, -25], [753, 538, -39], [723, 475, -52], [684, 431, -66], [789, 432, -27],
    #              [762, 347, -56], [744, 295, -78], [727, 248, -95], [841, 426, -39], [835, 326, -65], [828, 260, -89],
    #              [820, 204, -106], [889, 445, -54], [894, 356, -85], [892, 295, -107], [889, 239, -123],
    #              [933, 483, -71], [957, 421, -101], [973, 376, -115], [986, 334, -124]], 'bbox': (684, 204, 302, 448),
    #   'center': (835, 428), 'type': 'Right'}]
    # 如果能检测到手那么就进行下一步


    if hands:
        # 获取手部信息hands中的21个关键点信息
        lmList = hands[0]['lmList']
        hand_center = hands[0]['center']
        # 获取食指指尖坐标（仅保留食指，无需中指）
        x1, y1, z1 = lmList[8]  # 食指尖的关键点索引号为8

        # 检查哪个手指是朝上的
        fingers = detector.fingersUp(hands[0])
        print("fingers", fingers)

        # ################ 核心修改：仅为食指绘制紫色标记 ################
        # 绘制食指指尖的紫色圆圈（半径15，填充）
        cv2.circle(img, (x1, y1), 15, circle_color, cv2.FILLED)  # (255,0,255)是紫色

        # 记录当前手势状态
        current_state = fingers
        # 记录相同状态的帧数
        if (prev_state == current_state):
            frame = frame + 1
        else:
            frame = 0
        prev_state = current_state


        # 绘制轨迹代码部分
        trail.append((x1, y1))
        if len(trail) > max_trail_length:
            trail.pop(0)

        # 绘制轨迹
        for i in range(1, len(trail)):
            cv2.line(img, trail[i - 1], trail[i], (0, 255, 0), 7)  # 绿色轨迹线

        # 3. 检测蛇头与蛇身碰撞（核心逻辑）
        # 过滤掉最近的3个点（避免蛇头与刚走过的位置误判）
        try:
            if not toggle and len(trail) > 5:  # 蛇身长度足够时才检测
                for i in range(len(trail) - 7):  # 只检测较早的轨迹点
                    body_x, body_y = trail[i]
                    distance_to_body = math.hypot(x1 - body_x, y1 - body_y)
                    if distance_to_body < collision_threshold:
                        end_game()  # 碰撞触发结束
        except IndexError:
            end_game()


        # 判断两圆的距离
        distance = math.hypot(xC - x1, yC - y1)
        print(f"两圆圆心距离：{distance} 像素")

        # 判断是否出界
        if x1 > 900 or x1 <100 or y1 <100 or y1 > 500:
            end_game()


        # 后续逻辑保持不变...
        if fingers == [1, 1, 1, 1, 1] and frame >= 2 and toggle:
            cv2.putText(img, "Ready", (150, 50), cv2.FONT_HERSHEY_PLAIN, 3, (0, 255, 0), 3)
            start_game()

        elif fingers == [1, 1, 1, 1, 1]:
            cv2.putText(img, f"Score: {score}", (150, 50), cv2.FONT_HERSHEY_PLAIN, 3, (0, 255, 0), 3)
            cv2.circle(img, (xC, yC), 15, (0, 0, 255), cv2.FILLED)  # (0,0,255)是红色
            if distance < 20:
                max_trail_length += 10
                score += 1
                start_game()

        elif fingers == [0, 1, 1, 1, 1] and toggle:
            cv2.putText(img, "Set", (150, 50), cv2.FONT_HERSHEY_PLAIN, 3, (0, 255, 0), 3)
            toggle = False
            print("握紧")



    # 显示图像
    # 查看FPS
    cTime = time.time()  # 处理完一帧图像的时间
    fps = 1 / (cTime - pTime)
    pTime = cTime  # 重置起始时·

    # 显示图像，输入窗口名及图像数据
    cv2.imshow('frame', img)
    if cv2.waitKey(1) & 0xFF == 27:  # 每帧滞留20毫秒后消失，ESC键退出
        break

# 释放视频资源
cap.release()
cv2.destroyAllWindows()

# if __name__ == '__main__':