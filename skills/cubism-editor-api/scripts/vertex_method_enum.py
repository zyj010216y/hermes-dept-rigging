#!/usr/bin/env python3
"""Cubism External API 方法存在性探测（2026-08-05 验证，用于回答"某接口是否存在"）。

两类探测：
1. 方法名枚举：对候选方法名逐个调用，判别：
   - MethodNotFound                    -> 方法不存在
   - InvalidData/InvalidParameter(缺字段) -> 方法【存在】，需补全参数重试
   - Response OK                       -> 方法存在且已执行
   - Timeout                           -> 方法存在但可能挂起（如缺事务上下文）
2. 未知字段严格校验测试：给现有方法带疑似字段（如 Points/Vertices）调用，
   报 "Unknown field 'X' in message" = 协议层严格校验，该字段不存在。

用法（需 Editor 已启动、22033 已开）：
    <venv-python> vertex_method_enum.py                 # 枚举内置候选名
    <venv-python> vertex_method_enum.py --field-test     # 跑未知字段接受度测试
修改 CANDIDATES 或 FIELD_TESTS 以适配新调查。
"""
import asyncio
import json
import sys
import uuid

import websockets

TOKEN_FILE = "/Users/fee/.cubism-mcp/token.txt"
WS = "ws://localhost:22033"
MU = "a248fc6e14ad47828a2435c85f17a5a5"  # 换成 GetCurrentModelUID 的实际值

CANDIDATES = [
    # warp / deformer 顶点
    "EditWarpDeformerPoints", "EditWarpDeformerVertices", "EditWarpPoints",
    "SetWarpDeformerPoints", "SetWarpDeformerVertices", "SetWarpPoints",
    "EditDeformerPoints", "EditDeformerVertices", "SetDeformerPoints",
    "EditDeformer", "EditMesh", "EditMeshPoints", "EditMeshVertices",
    "MoveDeformerPoint", "MoveWarpPoint", "MoveVertex", "MoveVertices",
    # artmesh 顶点
    "EditArtMeshPoints", "EditArtMeshVertices", "SetArtMeshPoints",
    "SetArtMeshVertices", "SetMeshPoints", "SetMeshVertices",
    "EditVertices", "EditPoints", "SetPoints", "SetVertices",
    # 长命名变体
    "EditWarpDeformerVertexPositions", "SetWarpDeformerVertexPositions",
    "EditDeformerVertexPositions", "EditMeshVertexPositions",
    "SetArtMeshVertexPositions", "EditArtMeshVertexPositions",
    # 单数
    "EditWarpDeformerPoint", "EditArtMeshPoint", "EditDeformerPoint",
    # 其他
    "EditDeformers", "EditWarpDeformers", "EditArtMeshes",
    "MoveDeformerVertices", "MoveWarpVertices", "MoveArtMeshVertices",
    "SetDeformerVertexPositions", "SetMeshVertexPositions",
    "WarpDeformer", "GetWarpDeformerPoints", "GetDeformerPoints",
    "GetArtMeshPoints", "GetMeshPoints",
]

# 未知字段接受度测试（用真实对象 Id；全程 EditBegin/EditEnd(Cancel=true) 不落盘）
FIELD_TESTS = [
    ("EditArtMesh + Points", "EditArtMesh", {"ModelUID": MU, "Id": "HEAD",
        "Points": [{"X": 0, "Y": 0}]}),
    ("EditArtMesh + Vertices", "EditArtMesh", {"ModelUID": MU, "Id": "HEAD",
        "Vertices": [0.0, 0.0]}),
    ("EditArtMesh + VertexPositions", "EditArtMesh", {"ModelUID": MU, "Id": "HEAD",
        "VertexPositions": [{"X": 0, "Y": 0}]}),
    ("EditArtMesh 纯 Opacity 对照", "EditArtMesh", {"ModelUID": MU, "Id": "HEAD",
        "Opacity": 90}),
    ("EditRotationDeformer + Points", "EditRotationDeformer", {"ModelUID": MU,
        "Id": "DefHead", "Points": [{"X": 0, "Y": 0}]}),
]


async def main():
    token = open(TOKEN_FILE).read().strip()
    async with websockets.connect(WS) as ws:
        rid = uuid.uuid4().hex
        await ws.send(json.dumps({
            "Version": "1.1.0", "RequestId": rid, "Type": "Request",
            "Method": "RegisterPlugin", "Data": {"Token": token, "Name": "vertex-enum"},
        }))
        await asyncio.wait_for(ws.recv(), 10)

        async def call(method, data=None, timeout=4):
            rid = uuid.uuid4().hex
            await ws.send(json.dumps({
                "Version": "1.1.0", "RequestId": rid, "Type": "Request",
                "Method": method, "Data": data or {},
            }))
            try:
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout))
                    if msg.get("RequestId") == rid:
                        return msg
            except asyncio.TimeoutError:
                return None

        if "--field-test" in sys.argv:
            r = await call("EditBegin", {"Silent": True})
            print("EditBegin:", json.dumps(r.get("Data", r))[:150] if r else "TIMEOUT")
            for name, method, data in FIELD_TESTS:
                r = await call(method, data, timeout=8)
                if r is None:
                    print(f"{name:<32} TIMEOUT")
                else:
                    d = r.get("Data", {})
                    et = d.get("ErrorType", "") if isinstance(d, dict) else ""
                    desc = d.get("Description", "") if isinstance(d, dict) else ""
                    ok = "OK" if r.get("Type") == "Response" else f"{et}: {desc[:120]}"
                    print(f"{name:<32} {ok}")
            await call("EditEnd", {"Cancel": True})
            return

        print(f"{'METHOD':<40} {'RESULT'}")
        print("-" * 90)
        for m in CANDIDATES:
            r = await call(m)
            if r is None:
                verdict = "TIMEOUT (可能挂起/存在)"
            else:
                data = r.get("Data", {})
                et = data.get("ErrorType", "") if isinstance(data, dict) else ""
                desc = data.get("Description", "") if isinstance(data, dict) else ""
                if r.get("Type") == "Response":
                    verdict = f"RESPONSE OK (方法存在!) {json.dumps(data)[:200]}"
                elif et == "MethodNotFound":
                    verdict = "MethodNotFound (不存在)"
                elif et in ("InvalidData", "InvalidParameter"):
                    verdict = f"存在! {et}: {desc[:150]}"
                else:
                    verdict = f"存在? {et}: {desc[:150]}"
            print(f"{m:<40} {verdict}")


if __name__ == "__main__":
    asyncio.run(main())
