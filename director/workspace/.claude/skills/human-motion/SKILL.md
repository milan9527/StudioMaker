---
name: human-motion
description: 所有真人人物动起来的必经一步：给任何站立人物自动装上真人骨骼，再套真人动作捕捉（走路、转身、坐、行礼等）。凡是写实人物要走、要做手势、要行礼，或用户说“动作僵硬、走路摇晃、耸肩、姿势不对、滑步、衣服被拉扯”时先读。
metadata: {title: 人体骨骼与动作捕捉, group: 人物, from: 赤壁·周瑜, summary: 一分钟给任何写实人物装上真人骨骼，套真人动捕走路、行礼，并用数字检查摇晃、耸肩和滑步。适用于新做的人物和素材库里的旧人物。}
---
# 人体骨骼与动作捕捉

**适用于所有写实人物**，不分新旧、男女、长袍或铠甲。已在曹操、庞统（长袍大袖、叠手站姿）和黄盖（铠甲、佩剑、叉腰）身上跑通，周瑜用的是同一套骨骼。

## 两条规矩
1. 骨骼取自真人扫描库（Meta MHR），动作取自真人动作捕捉。**不手摆骨头，不手调关键帧，不用文字生成的走路。**
2. **先量后看。** 走路和手势都要过下面的数字，再出图给用户。

## 做法
准备一次，约 1 分钟、2 GB，只用 CPU：`bash .claude/lib/human/setup.sh ~/human_data`

1. **取形状**（GPU 机器上的 Blender）：人物正面朝 -Y，脚在 z=0，单位米，站立。
   `gpu run A 'blender -b models/NAME/model.blend -P .claude/lib/human/extract.py -- human/NAME.npz'`
2. **装骨骼**（会话里直接跑，约 1 分钟）：
   `bash .claude/lib/human/rig.sh human/NAME.npz human/NAME`
   它会找到关节、套上真人身体、把衣服分给骨头，再试一段走路和一个揖礼。
3. **看三张图**：`fit.jpg` 骨头在不在身体里；`walk.jpg`、`bow.jpg` 衣服有没有被扯。
   - 关节不准：写 `marks.json`，如 `{"l_wrist": [0.24, -0.11, 1.05]}`，作第三个参数。
   - 衣物分错：写 `rules.json`，如 `{"cape": "skirt", "sword": "stiff", "hat": "c_head"}`，作第四个参数（第三个填 `-`）。
4. **选动作**（`P=~/human_data/env/bin/python`，先 `export HUMAN_DATA=~/human_data`）：
   - 走路：`$P .claude/lib/human/clips.py walk human/NAME human/NAME/walk.npz 5`，可无限循环。`--stride .8` 步幅，`--slow 1.08` 放慢。女子、文人步子再小一点。
   - 揖礼：`$P .claude/lib/human/rite.py human/NAME human/NAME/bow.npz`。`--bow 60` 弯得更深，`--right` 右手在外（女子、丧礼）。
   - 其他：`clips.py find "sit"` 在两千多段里找，`clips.py take human/NAME OUT.npz 13_06 2 8` 取第 2 到 8 秒。
5. **写回模型**：
   `gpu run A 'blender -b models/NAME/model.blend -P .claude/lib/human/apply.py -- human/NAME models/NAME/moving.blend 走路=human/NAME/walk.npz 作揖=human/NAME/bow.npz'`
   得到带骨架「骨骼」和动作的文件，手指、肘、膝都绕 Z 轴弯。`look.py` 出检查图。

## 数字要求
| 量什么 | 合格 |
|---|---|
| 胯左右晃 | 小于 6 厘米，4–5 最好 |
| 上身左右歪 | 小于 3 度 |
| 骨盆前后扭 | 小于 16 度，约 10 最好 |
| **肩膀上提** | 抬手、行礼、按剑都不超过 1.5 厘米 |
| 手腕离目标 | 1 厘米以内 |
| 两手相接 | 陷入不超过 3 毫米 |

`clips.py measure` 会打印并写明 GOOD 或 NOT GOOD。坐、舞、太极不按走路的标准，看图判断。

## 手势怎样才自然
- **沉肩坠肘。** 手够不到时，靠弯腰、伸肘，不许提肩。周瑜的揖礼曾提肩 7 厘米，按剑提了 13 厘米，用户一眼看出“耸肩”；锁住肩膀位置后不到 1 厘米。
- 抬手时肘低于手；双臂抱圆。披膊、垫肩跟上臂不超过一半，否则看着也像耸肩。
- 弯腰从胯开始，胯后移约 10 厘米，背和头一条线，不要只弯脖子。
- 垂手时掌心朝大腿，拇指在前。
- 先查礼制再做动作：什么身份、对谁、手在哪、弯多深。平辈“时揖”30 度；着甲的人只揖不拜。
- 一个动作整段求解，不要几个姿势拼接。

## 衣物
- 袍、裙、甲裙先垂直下垂，再被腿推开，不能跟着骨盆翘。工具里有一根专门的“skirt_hang”负责下垂。
- 大袖从肩上连下来算袖子，贴在肚子前的衣料不是袖子。
- 硬的小件（甲片、纽扣、指甲）整块动；刀剑整把不弯。
- 站立、手势、小步可以直接渲染。大步、坐下、转身时长袍会穿帮，要再做布料模拟（`.claude/lib/person/zr/simr.py` 是一个实例），或换机位、切近景。
- **佩剑**：汉剑挂左侧，带子从鞘上的玉璏穿过；走路时左手按在剑格下方，作揖时松开，起身后再按回。

## 做不到的
- 两手叠在一起的人物，手指形状会保留原样；要精细手势，按 `measured-people` 换真人手模。
- 脸上的表情和口型不在这里，用人物自己的形态键。

## 来源与署名
MHR：Meta，Apache-2.0。动作：CMU 动作捕捉库 mocap.cs.cmu.edu，可商用，发表时注明“The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.” 只许研究用的动作库（AMASS、LAFAN1）不要用在作品里。
