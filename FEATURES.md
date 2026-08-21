# 题包目标特征（SD纠错标注任务）

- 快照来源：`web_analyse_util/snapshots/20260820_175949/`
- 页面：`https://www.skyvendorise.com/corpora/labeling/sdk?subTaskId=65636903&taskId=48944&projectId=5508`
- 任务：`【0819】SD纠错正式-玛达5000-08`（template id=3547，name=`SD纠错`）
- 技术栈：React + Ant Design v5（CSS Modules，类名带 hash 后缀 `_1pnte_*` / `_1pyai_*`）

## 概览

一个页面包含 **10 个题包**（pageSize=10），结构完全一致，纵向排布于可滚动容器
（`labelRender-root innerScroll` → `labelRender-scrollable`）。每个题包是一个
`labelRender-item`，内含 **左侧内容区** + **右侧回答区** 两栏。

## 题包结构（DOM）

```
labelRender-item                 # 一个题包
├── labelRender-item-content     # 内容区（只读）
│   ├── labelRender-item-area-head / area-head-name = "内容区" + dataId
│   └── labelRender-item-area-body
│       └── labelRender-item-content-wrap (×N, 动态数量)   # 每栏一列
│           ├── labelRender-item-content-title            # 列标题
│           └── dt-text-wrapper / dt-text-container       # 文本内容
└── labelRender-item-answer      # 回答区（可编辑）
    ├── labelRender-item-area-head = "回答区"
    └── labelRender-item-area-body
        └── labelRender-item-answer-wrap (×M)             # 每个答案字段一个 wrap
            ├── labelRender-item-answer-title (+ required *) 
            └── 具体控件
```

## 内容区（scheme.contentList，只读，列可动态增减）

| label | fieldId | fieldName | componentName |
|-------|---------|-----------|---------------|
| 原始SD | OXig03Qj | diarizen_sd_result | DtText |
| SD纠错原因 | vdavTJnB | diarizen_reason | DtText |
| SD复核原因 | y5kEtpC2 | visual_result | DtText |

- 数据来自 `dataList[i].data.<fieldName>`（均为字符串，`diarizen_sd_result` 是转义的 JSON 数组文本）。
- 本快照每题固定 3 列，但平台支持动态增减列。

## 回答区（scheme.answerList，7 个字段，顺序固定，可动态增减）

| # | label | fieldId | componentName | 选项 / 说明 | 回写 value 形态 |
|---|-------|---------|---------------|-------------|-----------------|
| 1 | 视频切分标注1 | qvwB4xc1 | DtVideoSegment | 视频+时间轴+片段列表 | 对象（见下） |
| 2 | 原始SD结果是否有错 | PKvOdDti | DtRadio (required) | 是 / 否 / 废弃 | `["否"]` 单值数组 |
| 3 | 废弃请表明原因 | 7QAuUL16 | DtInput | 条件显隐：`#('PKvOdDti').value === '废弃'` | 字符串（隐藏时为 null） |
| 4 | 视频类型 | stSxvlKq | DtCheckbox | normal / partial_offscreen / voiceover / inner_monologue / voice_change | `["voiceover（画外音）"]` 数组 |
| 5 | 是否重叠 | u4zTDKO4 | DtRadio | 是 / 否 | `["否"]` |
| 6 | 实际说话人数 | XVVVhLXm | DtRadio | 0 / 1 / 2 / 3 / 3+ | `["2"]` |
| 7 | 视觉特征 | rCIpEoMi | DtInput(textarea) | saveType=manual | 字符串 |

## 视频分段（DtVideoSegment，字段 1 内部结构）

- 视频 URL：`data.oss_path`（完整 mp4，带 OSS 签名参数）；相对路径 `data.video_path`。
- `enableWaveform=true`；`overallTextFieldName="jsonl"`（`data.jsonl` 是分段 JSON 文本）。
- 控件布局（`_container_1pnte_2` → `_mainContent_1pnte_14` 左 + `_sidebar_1pnte_986` 右）：
  - 左上 `_toolbar_1pnte_24`：播放/前后跳转/倍速、时间码/帧/fps 显示、音量/循环、撤销/重做、
    「添加片段」按钮（两个 input-number + 添加）、时间轴提示、缩放、帮助、折叠。
  - 左中 `_videoArea_1pnte_334` → `_videoElement_1pnte_67`（`<video>`）。
  - 左下方：可操作的视频片段条/时间轴（用于创建片段）。
  - 右侧 `_sidebar_1pnte_986`：「视频片段 (N)」列表，`rc-virtual-list` 虚拟列表，
    每项 `_virtualSegmentItem_1pnte_1080`（ant-v5-card）：
    - `_annotationHeader_1pnte_166`：`#N` 序号 + 「片段」标签 + 时长 + 折叠/删除按钮
    - `_annotationContent_1pnte_1149`：
      - 片段名称（`_labelText_1pnte_107`）→ input
      - 起始时间/帧 → input(s) + input-number(f)
      - 终止时间/帧 → input(s) + input-number(f)
      - `_questionSection_1pnte_114` → `_questionItem_1pnte_121`：
        - `_questionLabel` = "对话人"（annotationQuestions，fieldId=HD776Sjs，DtInput）
        - `_questionContent` → textarea + `_submitBar`（"已保存" + "提交"按钮）

## 回写目标（result.markResult）

`dataList[i].result.markResult` 是 **7 元素数组**，顺序与 answerList 一一对应，空值/条件隐藏处为 `null`：

```jsonc
[
  { "title": "视频切分标注1", "value": {
      "fps": 50,
      "timeSegments": [
        { "id": 1, "label": "新片段",
          "startTime": 0.013, "startFrame": 0,
          "endTime": 4.453, "endFrame": 0,
          "segmentAnswers": [ { "title": "对话人", "value": "SPEAKER_01" } ] }
      ]
  }},
  { "title": "原始SD结果是否有错", "value": ["否"] },
  null,                                          // 或 { "title":"废弃请表明原因","value":"..." }
  { "title": "视频类型", "value": ["voiceover（画外音）"] },
  { "title": "是否重叠", "value": ["否"] },
  { "title": "实际说话人数", "value": ["2"] },
  { "title": "视觉特征", "value": "说话人1:\n   外貌特征: ..." }
]
```

## API 端点（已捕获）

- `GET /api/v1/label/tasks/getLabelTaskInfo?taskId=48944` → 模板 + scheme（schema 单一事实源）。
- `GET /api/v1/label/center/subTask/{subTaskId}/data?page=1&pageSize=10&filter=...` → `dataList`（含 `data` 与 `result`）。
- `GET /api/v1/label/center/subTask/{subTaskId}/summary` → `{total:10, mistakeCount:0}`。
- `GET /api/v1/label/mistake/{taskId}/item-details?dataIdList=...`。
- `POST /api/v1/label/center/{subTaskId}/session`（返回 `sessionId`）、`POST /api/v1/label/center/timer`（心跳）。

### 会话 / 保存 / 提交流程（快照 20260820_182956、20260820_183401）

1. `POST /api/v1/label/center/{subTaskId}/session`（form 体 `subTaskId=...`）→ 响应 `data` 为 `sessionId` 字符串。
2. `POST /api/v1/label/center/timer`（心跳，form 体 `sessionId=...`）。
3. **保存答案** `POST /api/v1/label/center/subTask/{subTaskId}/data`（JSON，header `Content-Type: application/json`）：
   ```jsonc
   {
     "dataList": [ { /* 单个题包对象，结构同 GET data 的 dataList[i] */ } ],
     "timestamp": 1787222030133          // 客户端毫秒时间戳
   }
   ```
   响应 `{"code":0,"data":true,...}`。逐题保存；字段变更后由前端自动触发（显示“已保存”）。
4. **提交任务** `POST /api/v1/label/center/subTask/{subTaskId}/commit`（JSON `{"subTaskId":"65636903"}`，
   header `Content-Type: application/json` + `Labelsessionid`）→ `{"data":true}`，成功后跳转回上一级。

> 认证：登录态由内嵌 Chromium cookie 自动携带；`session`/`timer` 用 form 体，`save`/`commit` 用 JSON 体。

### 保存报文中的题包对象（dataList[i]）

写回时直接把 GET `dataList[i]` 原对象（含 `data`、`result`、`labelDate`、`userId`、`status`、
`batchId`、`type`、`isAllRequiredLabeled`、`subTaskId` 等全部字段）带上，仅替换 `result.markResult`：

- `data`：内容字段原样回传（`diarizen_sd_result` / `diarizen_reason` / `visual_result` / `video_path` /
  `oss_path` / `jsonl` / `no_speaker` / `diarizen_corrected_sd` / `oss_bucket` / `video_id` 等）。
- `result.markResult`：**只保留已作答字段**，按 answerList 顺序排列，`{title, value}` 形式，
  **条件隐藏字段直接省略**（不占位 null）。

读取 vs 写入的 markResult 差异（重要）：

- **读（GET data）**：markResult 是定长 7 元素数组，与 answerList 一一对应，隐藏/未答处为 `null`。
- **写（POST data）**：markResult 省略 `null` 项。例如“原始SD结果是否有错=否”时，`废弃请表明原因`
  不被包含，最终 6 个元素：
  ```json
  [
    {"title":"视频切分标注1","value":{"fps":50,"timeSegments":[{"id":1,"label":"新片段","startTime":0.013,"startFrame":0,"endTime":4.453,"endFrame":0,"segmentAnswers":[{"title":"对话人","value":"SPEAKER_01"}]}]}},
    {"title":"原始SD结果是否有错","value":["否"]},
    {"title":"视频类型","value":["voiceover（画外音）"]},
    {"title":"是否重叠","value":["否"]},
    {"title":"实际说话人数","value":["2"]},
    {"title":"视觉特征","value":"说话人1:\n    外貌特征: 画外音\n    年龄与性别: 中年，男性\n说话人2:\n    外貌特征: 画外音\n    年龄与性别: 中年，男性"}
  ]
  ```
- 单选/多选字段 value 均为**字符串数组**（多选可多值）；填空/文本字段 value 为**字符串**。
