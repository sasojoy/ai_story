# 宣傳片動態鏡頭試生（主機，2026-12-24）

- `zhangjiao_wan22_5s.mp4`：張角，704×1280、24fps、121 格（5 秒）。
- `zhangjiao_wan22_frames.png`：第 0、40、80、120 格並排。
- `zhangjiao_916_input.png`：輸入圖（立繪透明底合成白底、上下補白到 9:16）。
- `zhangjiao_wan22_workflow_api.json`：ComfyUI API 格式工作流（照內建範本 video_wan2_2_5B_ti2v）。

模型：Wan 2.2 TI2V-5B fp16＋umt5_xxl fp8＋wan2.2 vae（Comfy-Org repackaged，共 18.1GB）。
設定：20 步、cfg 5、uni_pc／simple、shift 8、種子 20261224。

主機：RTX 5070 12GB、ComfyUI 0.43.0。一段 5 秒約 50 分鐘：開生前顯存已用 11.6GB
（Ollama 卸了，其他桌面程式與 facefusion 占著），模型大半放在系統記憶體裡跑；峰值 11.9GB。
