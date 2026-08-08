#!/usr/bin/env python3
"""Cubism Editor 外部 API 通用探测脚本。

用法：
  python cubism_probe.py                        # 默认电池：注册+版本+文档+模型+授权+模式
  python cubism_probe.py GetAPIVersion GetDocuments   # 追加任意方法

运行环境：需要 websockets 库（cubism-mcp-full 的 .venv/bin/python 即可）。
token 从 ~/.cubism-mcp/token.txt 读取（复用已授权 token 免弹窗）。
"""
import asyncio
import json
import sys
import uuid

import websockets

TOKEN_FILE = "/Users/fee/.cubism-mcp/token.txt"
URL = "ws://localhost:22033"

DEFAULT_METHODS = ["GetAPIVersion", "GetDocuments", "GetCurrentModelUID",
                   "GetIsApproval", "GetIsEditApproval", "GetCurrentEditMode"]


async def main():
    token = ""
    try:
        with open(TOKEN_FILE) as f:
            token = f.read().strip()
    except FileNotFoundError:
        print(f"[!] 未找到 token 文件 {TOKEN_FILE}（首次连接需在 Editor 弹窗授权）")

    methods = sys.argv[1:] or DEFAULT_METHODS

    async with websockets.connect(URL) as ws:
        # 注册（响应带 Token，若变化需回写文件）
        rid = uuid.uuid4().hex
        await ws.send(json.dumps({"Version": "1.1.0", "RequestId": rid, "Type": "Request",
                                  "Method": "RegisterPlugin",
                                  "Data": {"Token": token, "Name": "ac-probe"}}))
        resp = json.loads(await asyncio.wait_for(ws.recv(), 10))
        print("REGISTER:", json.dumps(resp, ensure_ascii=False)[:200])

        async def call(method, data=None, timeout=8):
            r2 = uuid.uuid4().hex
            await ws.send(json.dumps({"Version": "1.1.0", "RequestId": r2, "Type": "Request",
                                      "Method": method, "Data": data or {}}))
            try:
                while True:
                    m = json.loads(await asyncio.wait_for(ws.recv(), timeout))
                    if m.get("RequestId") == r2:
                        return m
                    if m.get("Type") == "Event":
                        print(f"  EVENT:", json.dumps(m, ensure_ascii=False)[:200])
            except asyncio.TimeoutError:
                return {"Type": "Timeout", "Method": method,
                        "Note": "服务器无响应（该接口可能需要在特定状态下才返回）"}

        for m in methods:
            r = await call(m)
            print(f"{m}: {json.dumps(r, ensure_ascii=False)[:400]}")


asyncio.run(main())
