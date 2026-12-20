# 球员工坊前端（独立 UI 目录）

这个目录就是可以单独交给前端/其他 AI 修改的 UI 层，不需要碰 Tkinter。

## 启动本地服务

在工具根目录双击 `启动前端服务.cmd`，或：
```powershell
python -B app\server.py
```
然后打开 `http://127.0.0.1:8765/`。

- 后端：`app\server.py`，复用原有 `store / draft / commit / fields / appearance / faces / backups` 等模块。
- 当前 `index.html` 是 Claude 改版产出的静态 UI 原型，数据是示例；后端 API 已经就绪，前端完成接口对接后即可替换使用。
- 完整本地 API 文档见仓库根目录 `data\handoff\player-workshop-local-api.md`；
  早期 UI 字段约定见 `data\handoff\player-workshop-ui-api.md`。

## API 入口

```text
GET  /api/state                   卡表、当前卡、草稿、游戏状态
GET  /api/cards                   只取卡表
POST /api/action                  {"action":"...","payload":{...}}
```

完整 action：`init`、`refreshCards`、`selectCard`、`searchPerson`、`applyPerson`、
`setDraftField`、`setSkills`、`setCom`、`setModel`、`validateDraft`、`commitDraft`、
`applyCardChanges`、`discardDraft`、`deleteCard`、`uninstallFace`、`openFaces`、
`faceFields`、`openBackups`、`backupAction`、`facePreview`、`faceUpload`、`faceClear`、
`buildCardFace`、`revertCardFace`。

前端接入时把当前 `player-workshop-action` 的 CustomEvent 转发到 `/api/action` 即可。
例如：
```js
window.addEventListener('player-workshop-action', async (e) => {
  const {action, payload} = e.detail;
  const r = await fetch('/api/action', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({action, payload})
  });
  const out = await r.json();
  if (!out.ok) console.warn(out.error);
});
```

写盘类操作由后端再次检查游戏是否在运行；请完全不同时仍保留前端确认弹窗。
