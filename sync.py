#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI 模型价格同步与倍率生成工具 (pricing-sync)
- 精准管理：默认仅包含你配置的官方厂商核心模型，避免杂乱冗余
- 干净纯粹：支持单厂商测试（--provider），方便测试特定官网
- 汇率自适应：自动折算国内人民币模型
- 规范产出：输出符合 New API 标准的 ratio_config.json
"""

import os
import sys
import json
import time
import argparse
from typing import Dict, Any, Tuple, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROVIDERS_FILE = os.path.join(BASE_DIR, "providers.json")
OVERRIDES_FILE = os.path.join(BASE_DIR, "overrides.json")
OUTPUT_FILE = os.path.join(BASE_DIR, "ratio_config.json")

# 汇率配置 (1 USD 兑换多少 RMB，默认 7.2)
DEFAULT_USD_TO_CNY = float(os.getenv("USD_CNY_RATE", "7.2"))
CNY_TO_USD = 1.0 / DEFAULT_USD_TO_CNY

# ==============================================================================
# 官方核心厂商模型基准 (Google-Gemini 最新模型列表)
# ==============================================================================
OFFICIAL_MODELS = {
    # Gemini 4 系列 (Carbon/Argon 已于 2026-12-01 起恢复原价)
    "gemini-4-carbon": {
        "provider": "Google-Gemini",
        "in": 4.00,
        "out": 20.00,
        "cache": 0.20,
    },
    "gemini-4-argon": {
        "provider": "Google-Gemini",
        "in": 4.00,
        "out": 20.00,
        "cache": 0.20,
    },
    "gemini-4-neon": {
        "provider": "Google-Gemini",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.15,
    },
    "gemini-helium": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 7.50,
        "cache": 0.075,
    },
    "gemini-4-hydrogen": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 7.50,
        "cache": 0.075,
    },
    "gemini-live-1": {
        "provider": "Google-Gemini",
        "in": 0.75,
        "out": 4.50,
        "cache": 0.0375,
        "audio_in": 3.00,
        "audio_out": 12.00,
    },
    "gemini-4-live": {
        "provider": "Google-Gemini",
        "in": 0.75,
        "out": 4.50,
        "cache": 0.00,
        "audio_in": 3.00,
        "audio_out": 12.00,
    },
    "gemini-4-live-translate": {
        "provider": "Google-Gemini",
        "in": 3.50,
        "out": 21.00,
        "cache": 0.00,
        "audio_in": 3.50,
        "audio_out": 21.00,
    },
    "gemini-transcribe-1": {
        "provider": "Google-Gemini",
        "in": 1.25,
        "out": 7.50,
        "cache": 0.00,
        "audio_in": 1.25,
    },
    "gemini-transcribe-live-1": {
        "provider": "Google-Gemini",
        "in": 2.50,
        "out": 15.00,
        "cache": 0.00,
        "audio_in": 2.50,
    },
    "gemini-nano-banana-3": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 7.50,
        "cache": 0.00,
        "image_out": 30.00,
    },
    # Gemini 3.8 / 3.7 / 3.6 Flash (享受 2026-12-31 前促销半价)
    "gemini-3.8-flash": {
        "provider": "Google-Gemini",
        "in": 0.75,
        "out": 3.75,
        "cache": 0.075,
    },
    "gemini-3.7-flash": {
        "provider": "Google-Gemini",
        "in": 0.75,
        "out": 3.75,
        "cache": 0.075,
    },
    "gemini-3.6-flash": {
        "provider": "Google-Gemini",
        "in": 0.75,
        "out": 3.75,
        "cache": 0.075,
    },
    # Gemini 3.5 系列
    "gemini-3.5-flash": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 9.00,
        "cache": 0.15,
    },
    "gemini-3.5-flash-lite": {
        "provider": "Google-Gemini",
        "in": 0.30,
        "out": 2.50,
        "cache": 0.03,
    },
    # Gemini 3.1 系列
    "gemini-3.1-flash-lite": {
        "provider": "Google-Gemini",
        "in": 0.25,
        "out": 1.50,
        "cache": 0.025,
    },
    "gemini-3.1-pro-preview": {
        "provider": "Google-Gemini",
        "in": 2.00,
        "out": 12.00,
        "cache": 0.20,
        "tier": {
            "threshold": 200000,
            "in": 4.00,
            "out": 18.00,
            "cache": 0.40,
        },
    },
    # Gemini 3 Flash Preview
    "gemini-3-flash-preview": {
        "provider": "Google-Gemini",
        "in": 0.50,
        "out": 3.00,
        "cache": 0.05,
    },
    # Gemini 2.5 系列
    "gemini-2.5-pro": {
        "provider": "Google-Gemini",
        "in": 1.25,
        "out": 10.00,
        "cache": 0.125,
        "tier": {
            "threshold": 200000,
            "in": 2.50,
            "out": 15.00,
            "cache": 0.25,
        },
    },
    "gemini-2.5-flash": {
        "provider": "Google-Gemini",
        "in": 0.30,
        "out": 2.50,
        "cache": 0.03,
    },
    "gemini-2.5-flash-lite": {
        "provider": "Google-Gemini",
        "in": 0.10,
        "out": 0.40,
        "cache": 0.01,
    },
    "genie-4": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 9.00,
        "cache": 0.00,
    },
    "gemini-omni-1.2-flash": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 9.00,
        "cache": 0.00,
    },
    "gemini-omni-1.1-flash": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 9.00,
        "cache": 0.00,
    },
    "gemini-omni-flash": {
        "provider": "Google-Gemini",
        "in": 1.50,
        "out": 9.00,
        "cache": 0.15,
    },
    # 决策与向量嵌入
    "gemini-decision-2": {
        "provider": "Google-Gemini",
        "in": 0.10,
        "out": 0.00,
        "cache": 0.00,
    },
    "gemini-decision": {
        "provider": "Google-Gemini",
        "in": 0.10,
        "out": 0.00,
        "cache": 0.00,
    },
    "gemini-embedding-2": {
        "provider": "Google-Gemini",
        "in": 0.20,
        "out": 0.00,
        "cache": 0.00,
    },
    "gemini-embedding": {
        "provider": "Google-Gemini",
        "in": 0.15,
        "out": 0.00,
        "cache": 0.00,
    },
    # --------------------------------------------------------------------------
    # OpenAI 官方核心模型
    # --------------------------------------------------------------------------
    # GPT-6 系列
    "gpt-6.3-astra": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 40.0,
        "cache": 0.40,
        "cache_write": 10.0,
        "tier": {
            "threshold": 272000,
            "in": 16.0,
            "out": 60.0,
            "cache": 0.80,
            "cache_write": 20.0,
        },
    },
    "gpt-6.2-astra": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 40.0,
        "cache": 0.40,
        "cache_write": 10.0,
        "tier": {
            "threshold": 272000,
            "in": 16.0,
            "out": 60.0,
            "cache": 0.80,
            "cache_write": 20.0,
        },
    },
    "gpt-6.2-sol": {
        "provider": "OpenAI",
        "in": 2.0,
        "out": 10.0,
        "cache": 0.10,
        "cache_write": 2.50,
        "tier": {
            "threshold": 272000,
            "in": 4.0,
            "out": 15.0,
            "cache": 0.20,
            "cache_write": 5.0,
        },
    },
    "gpt-6.2-astra-law": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 40.0,
        "cache": 0.40,
        "cache_write": 10.0,
        "tier": {
            "threshold": 272000,
            "in": 16.0,
            "out": 60.0,
            "cache": 0.80,
            "cache_write": 20.0,
        },
    },
    "gpt-6-astra-law": {
        "provider": "OpenAI",
        "in": 10.0,
        "out": 50.0,
        "cache": 1.0,
        "tier": {
            "threshold": 272000,
            "in": 20.0,
            "out": 75.0,
            "cache": 2.0,
        },
    },
    "gpt-6-cyber": {
        "provider": "OpenAI",
        "in": 20.0,
        "out": 100.0,
        "cache": 2.0,
        "cache_write": 25.0,
        "tier": {
            "threshold": 272000,
            "in": 40.0,
            "out": 150.0,
            "cache": 4.0,
            "cache_write": 50.0,
        },
    },
    "gpt-6-rosalind": {
        "provider": "OpenAI",
        "in": 10.0,
        "out": 50.0,
        "cache": 1.0,
        "cache_write": 12.5,
        "tier": {
            "threshold": 272000,
            "in": 20.0,
            "out": 75.0,
            "cache": 2.0,
            "cache_write": 25.0,
        },
    },
    "gpt-6-astra": {
        "provider": "OpenAI",
        "in": 10.0,
        "out": 50.0,
        "cache": 1.0,
        "cache_write": 12.5,
        "tier": {
            "threshold": 272000,
            "in": 20.0,
            "out": 75.0,
            "cache": 2.0,
            "cache_write": 25.0,
        },
    },
    "gpt-6.1-sol": {
        "provider": "OpenAI",
        "in": 2.0,
        "out": 10.0,
        "cache": 0.10,
        "cache_write": 2.50,
        "tier": {
            "threshold": 272000,
            "in": 4.0,
            "out": 15.0,
            "cache": 0.20,
            "cache_write": 5.0,
        },
    },
    "gpt-6.1-terra": {
        "provider": "OpenAI",
        "in": 1.0,
        "out": 5.0,
        "cache": 0.05,
        "cache_write": 1.25,
        "tier": {
            "threshold": 272000,
            "in": 2.0,
            "out": 7.5,
            "cache": 0.10,
            "cache_write": 2.50,
        },
    },
    "gpt-6-sol": {
        "provider": "OpenAI",
        "in": 2.0,
        "out": 10.0,
        "cache": 0.20,
        "cache_write": 2.50,
        "tier": {
            "threshold": 272000,
            "in": 4.0,
            "out": 15.0,
            "cache": 0.40,
            "cache_write": 5.0,
        },
    },
    "gpt-6-luna": {
        "provider": "OpenAI",
        "in": 0.10,
        "out": 0.50,
        "cache": 0.01,
        "cache_write": 0.125,
        "tier": {
            "threshold": 272000,
            "in": 0.20,
            "out": 0.75,
            "cache": 0.02,
            "cache_write": 0.25,
        },
    },
    # GPT-5 系列
    "gpt-5.6-sol": {
        "provider": "OpenAI",
        "in": 5.0,
        "out": 30.0,
        "cache": 0.5,
        "cache_write": 6.25,
        "tier": {
            "threshold": 272000,
            "in": 10.0,
            "out": 45.0,
            "cache": 1.0,
            "cache_write": 12.5,
        },
    },
    "gpt-5.6-terra": {
        "provider": "OpenAI",
        "in": 2.0,
        "out": 12.0,
        "cache": 0.2,
        "cache_write": 2.5,
        "tier": {
            "threshold": 272000,
            "in": 4.0,
            "out": 18.0,
            "cache": 0.4,
            "cache_write": 5.0,
        },
    },
    "gpt-5.6-luna": {
        "provider": "OpenAI",
        "in": 0.2,
        "out": 1.2,
        "cache": 0.02,
        "cache_write": 0.25,
        "tier": {
            "threshold": 272000,
            "in": 0.4,
            "out": 1.8,
            "cache": 0.04,
            "cache_write": 0.5,
        },
    },
    "gpt-5.6-cyber": {
        "provider": "OpenAI",
        "in": 12.5,
        "out": 75.0,
        "cache": 1.25,
        "cache_write": 15.625,
    },
    "gpt-5.5-cyber": {
        "provider": "OpenAI",
        "in": 12.5,
        "out": 75.0,
        "cache": 1.25,
    },
    "gpt-5.5": {
        "provider": "OpenAI",
        "in": 5.0,
        "out": 30.0,
        "cache": 0.5,
        "tier": {
            "threshold": 272000,
            "in": 10.0,
            "out": 45.0,
            "cache": 1.0,
        },
    },
    "gpt-5.5-pro": {
        "provider": "OpenAI",
        "in": 30.0,
        "out": 180.0,
        "cache": 0.0,
        "tier": {
            "threshold": 272000,
            "in": 60.0,
            "out": 270.0,
            "cache": 0.0,
        },
    },
    "gpt-5.4": {
        "provider": "OpenAI",
        "in": 2.5,
        "out": 15.0,
        "cache": 0.25,
        "tier": {
            "threshold": 272000,
            "in": 5.0,
            "out": 22.5,
            "cache": 0.5,
        },
    },
    "gpt-5.4-pro": {
        "provider": "OpenAI",
        "in": 30.0,
        "out": 180.0,
        "cache": 0.0,
        "tier": {
            "threshold": 272000,
            "in": 60.0,
            "out": 270.0,
            "cache": 0.0,
        },
    },
    "gpt-5.4-mini": {
        "provider": "OpenAI",
        "in": 0.75,
        "out": 4.5,
        "cache": 0.075,
    },
    "gpt-5.4-nano": {
        "provider": "OpenAI",
        "in": 0.20,
        "out": 1.25,
        "cache": 0.02,
    },
    "gpt-5.2": {
        "provider": "OpenAI",
        "in": 1.75,
        "out": 14.0,
        "cache": 0.175,
    },
    "gpt-5.2-pro": {
        "provider": "OpenAI",
        "in": 21.0,
        "out": 168.0,
        "cache": 0.0,
    },
    "gpt-5.1": {
        "provider": "OpenAI",
        "in": 1.25,
        "out": 10.0,
        "cache": 0.125,
    },
    "gpt-5": {
        "provider": "OpenAI",
        "in": 1.25,
        "out": 10.0,
        "cache": 0.125,
    },
    "gpt-5-pro": {
        "provider": "OpenAI",
        "in": 15.0,
        "out": 120.0,
        "cache": 0.0,
    },
    "gpt-5-mini": {
        "provider": "OpenAI",
        "in": 0.25,
        "out": 2.0,
        "cache": 0.025,
    },
    "gpt-5-nano": {
        "provider": "OpenAI",
        "in": 0.05,
        "out": 0.40,
        "cache": 0.005,
    },
    "gpt-5.3-codex": {
        "provider": "OpenAI",
        "in": 1.75,
        "out": 14.0,
        "cache": 0.175,
    },
    # 推理模型 (o-Series)
    "o4-mini": {
        "provider": "OpenAI",
        "in": 1.10,
        "out": 4.40,
        "cache": 0.275,
    },
    "o3-mini": {
        "provider": "OpenAI",
        "in": 1.10,
        "out": 4.40,
        "cache": 0.55,
    },
    "o3": {
        "provider": "OpenAI",
        "in": 2.00,
        "out": 8.00,
        "cache": 0.50,
    },
    "o3-pro": {
        "provider": "OpenAI",
        "in": 20.0,
        "out": 80.0,
        "cache": 0.0,
    },
    "o1": {
        "provider": "OpenAI",
        "in": 15.0,
        "out": 60.0,
        "cache": 7.5,
    },
    "o1-pro": {
        "provider": "OpenAI",
        "in": 150.0,
        "out": 600.0,
        "cache": 0.0,
    },
    # GPT-4.1 系列
    "gpt-4.1": {
        "provider": "OpenAI",
        "in": 2.00,
        "out": 8.00,
        "cache": 0.50,
    },
    "gpt-4.1-mini": {
        "provider": "OpenAI",
        "in": 0.40,
        "out": 1.60,
        "cache": 0.10,
    },
    "gpt-4.1-nano": {
        "provider": "OpenAI",
        "in": 0.10,
        "out": 0.40,
        "cache": 0.025,
    },
    # 经典主力模型
    "gpt-4o": {
        "provider": "OpenAI",
        "in": 2.50,
        "out": 10.00,
        "cache": 1.25,
    },
    "gpt-4o-mini": {
        "provider": "OpenAI",
        "in": 0.15,
        "out": 0.60,
        "cache": 0.075,
    },
    "gpt-4-turbo": {
        "provider": "OpenAI",
        "in": 10.0,
        "out": 30.0,
        "cache": 0.0,
    },
    "gpt-3.5-turbo": {
        "provider": "OpenAI",
        "in": 0.50,
        "out": 1.50,
        "cache": 0.0,
    },
    # 向量嵌入
    "text-embedding-3-small": {
        "provider": "OpenAI",
        "in": 0.02,
        "out": 0.0,
        "cache": 0.0,
    },
    "text-embedding-3-large": {
        "provider": "OpenAI",
        "in": 0.13,
        "out": 0.0,
        "cache": 0.0,
    },
    "text-embedding-ada-002": {
        "provider": "OpenAI",
        "in": 0.10,
        "out": 0.0,
        "cache": 0.0,
    },
    # 动态与搜索模型
    "chat-latest": {
        "provider": "OpenAI",
        "in": 5.0,
        "out": 30.0,
        "cache": 0.50,
    },
    "gpt-5-search-api": {
        "provider": "OpenAI",
        "in": 1.25,
        "out": 10.0,
        "cache": 0.125,
    },
    # 生命科学模型 (Rosalind)
    "gpt-rosalind-research": {
        "provider": "OpenAI",
        "in": 5.0,
        "out": 25.0,
        "cache": 0.50,
    },
    "gpt-rosalind-discovery": {
        "provider": "OpenAI",
        "in": 5.0,
        "out": 25.0,
        "cache": 0.50,
    },
    # 实时对话模型 (Realtime)
    "gpt-realtime-2.1": {
        "provider": "OpenAI",
        "in": 4.0,
        "out": 24.0,
        "cache": 0.40,
    },
    "gpt-realtime-2.1-mini": {
        "provider": "OpenAI",
        "in": 0.60,
        "out": 2.40,
        "cache": 0.06,
    },
    # 图像生成模型 (GPT-Image 2.6，按 Image 模态 Token 标准价计费)
    "gpt-image-2.6-sunburst": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 30.0,
        "cache": 2.0,
    },
    "gpt-image-2.6-flare": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 30.0,
        "cache": 2.0,
    },
    "gpt-image-2.6": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 30.0,
        "cache": 2.0,
    },
    "gpt-image-2-6": {
        "provider": "OpenAI",
        "in": 8.0,
        "out": 30.0,
        "cache": 2.0,
    },
    # --------------------------------------------------------------------------
    # Anthropic 官方核心模型
    # --------------------------------------------------------------------------
    # Claude Fable 5 系列 (前沿推理代理)
    "claude-fable-5-2": {
        "provider": "Anthropic",
        "in": 8.00,
        "out": 40.00,
        "cache": 0.20,
        "cache_write": 10.00,
    },
    "claude-fable-5-1": {
        "provider": "Anthropic",
        "in": 10.00,
        "out": 50.00,
        "cache": 0.25,
        "cache_write": 12.50,
    },
    "claude-fable-5": {
        "provider": "Anthropic",
        "in": 10.00,
        "out": 50.00,
        "cache": 1.00,
        "cache_write": 12.50,
    },
    # Claude Mythos 5 系列 (限量开放)
    "claude-mythos-5-2": {
        "provider": "Anthropic",
        "in": 8.00,
        "out": 40.00,
        "cache": 0.20,
        "cache_write": 10.00,
    },
    "claude-mythos-5-1": {
        "provider": "Anthropic",
        "in": 10.00,
        "out": 50.00,
        "cache": 0.25,
        "cache_write": 12.50,
    },
    "claude-mythos-5": {
        "provider": "Anthropic",
        "in": 10.00,
        "out": 50.00,
        "cache": 1.00,
        "cache_write": 12.50,
    },
    # Claude Opus 5 系列
    "claude-opus-5-6": {
        "provider": "Anthropic",
        "in": 4.00,
        "out": 20.00,
        "cache": 0.20,
        "cache_write": 5.00,
    },
    "claude-opus-5-5": {
        "provider": "Anthropic",
        "in": 4.00,
        "out": 20.00,
        "cache": 0.20,
        "cache_write": 5.00,
    },
    "claude-opus-5": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    # Claude Opus 4.x 系列
    "claude-opus-4-8": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    "claude-opus-4-7": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    "claude-opus-4-6": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    "claude-opus-4-5": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    "claude-opus-4-5-20251101": {
        "provider": "Anthropic",
        "in": 5.00,
        "out": 25.00,
        "cache": 0.50,
        "cache_write": 6.25,
    },
    "claude-opus-4-1": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-opus-4-1-20250805": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-opus-4": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-opus-4-20250514": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    # Claude Sonnet 5 系列
    "claude-sonnet-5-6": {
        "provider": "Anthropic",
        "in": 2.00,
        "out": 10.00,
        "cache": 0.10,
        "cache_write": 2.50,
    },
    "claude-sonnet-5-5": {
        "provider": "Anthropic",
        "in": 2.00,
        "out": 10.00,
        "cache": 0.10,
        "cache_write": 2.50,
    },
    "claude-sonnet-5": {
        "provider": "Anthropic",
        "in": 2.00,
        "out": 10.00,
        "cache": 0.20,
        "cache_write": 2.50,
    },
    # Claude Sonnet 4.x 系列
    "claude-sonnet-4-6": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-sonnet-4-5": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-sonnet-4-5-20250929": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-sonnet-4": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-sonnet-4-20250514": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    # Claude Haiku 5.5 (prompt > 100K tokens 时整单按高价计费)
    "claude-haiku-5-5": {
        "provider": "Anthropic",
        "in": 0.10,
        "out": 0.50,
        "cache": 0.01,
        "cache_write": 0.125,
        "tier": {
            "threshold": 100000,
            "in": 0.50,
            "out": 2.50,
            "cache": 0.05,
            "cache_write": 0.625,
        },
    },
    # Claude Haiku 4.5 系列
    "claude-haiku-4-5": {
        "provider": "Anthropic",
        "in": 1.00,
        "out": 5.00,
        "cache": 0.10,
        "cache_write": 1.25,
    },
    "claude-haiku-4-5-20251001": {
        "provider": "Anthropic",
        "in": 1.00,
        "out": 5.00,
        "cache": 0.10,
        "cache_write": 1.25,
    },
    # Claude 3.7 系列
    "claude-3-7-sonnet": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-7-sonnet-20250219": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-7-sonnet-latest": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    # Claude 3.5 系列
    "claude-3-5-sonnet": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-5-sonnet-20241022": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-5-sonnet-20240620": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-5-sonnet-latest": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-5-haiku": {
        "provider": "Anthropic",
        "in": 0.80,
        "out": 4.00,
        "cache": 0.08,
        "cache_write": 1.00,
    },
    "claude-3-5-haiku-20241022": {
        "provider": "Anthropic",
        "in": 0.80,
        "out": 4.00,
        "cache": 0.08,
        "cache_write": 1.00,
    },
    "claude-3-5-haiku-latest": {
        "provider": "Anthropic",
        "in": 0.80,
        "out": 4.00,
        "cache": 0.08,
        "cache_write": 1.00,
    },
    # Claude 3 系列
    "claude-3-opus": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-3-opus-20240229": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-3-opus-latest": {
        "provider": "Anthropic",
        "in": 15.00,
        "out": 75.00,
        "cache": 1.50,
        "cache_write": 18.75,
    },
    "claude-3-haiku": {
        "provider": "Anthropic",
        "in": 0.25,
        "out": 1.25,
        "cache": 0.025,
        "cache_write": 0.3125,
    },
    "claude-3-haiku-20240307": {
        "provider": "Anthropic",
        "in": 0.25,
        "out": 1.25,
        "cache": 0.025,
        "cache_write": 0.3125,
    },
    "claude-3-sonnet": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
    "claude-3-sonnet-20240229": {
        "provider": "Anthropic",
        "in": 3.00,
        "out": 15.00,
        "cache": 0.30,
        "cache_write": 3.75,
    },
}


def load_json(filepath: str, default: Any = None) -> Any:
    if not os.path.exists(filepath):
        return default if default is not None else {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"⚠️ 读取 {filepath} 失败: {e}", file=sys.stderr)
        return default if default is not None else {}


def calculate_ratios(raw_price: Dict[str, Any]) -> Tuple[float, float, float, float]:
    currency = raw_price.get("cur", "USD")
    rate = CNY_TO_USD if currency == "CNY" else 1.0

    inp_usd = raw_price["in"] * rate
    out_usd = raw_price["out"] * rate
    cache_usd = raw_price.get("cache", 0.0) * rate
    cache_write_usd = raw_price.get("cache_write", 0.0) * rate

    if inp_usd == 0:
        return 0.0, 0.0, 0.0, 0.0

    model_ratio = round(inp_usd / 2.0, 6)
    completion_ratio = round(out_usd / inp_usd, 4)
    cache_ratio = round(cache_usd / inp_usd, 4) if cache_usd > 0 else 0.0
    create_cache_ratio = round(cache_write_usd / inp_usd, 4) if cache_write_usd > 0 else 0.0

    return model_ratio, completion_ratio, cache_ratio, create_cache_ratio


def fmt_num(val: float) -> str:
    """格式化单价值，整数转为 int 去掉多余 .0，小数去除无效尾随 0"""
    if val == int(val):
        return str(int(val))
    return f"{val:.6f}".rstrip("0").rstrip(".")


def generate_billing_expr(raw_price: Dict[str, Any]) -> str:
    """
    根据 New API (QuantumNous/new-api) 官方规范 (pkg/billingexpr/expr.md)
    为全部按量模型统一生成自包含的 expr-lang 规范表达式（兼容新版 rc48+ expressionPriority 同步规则）
    规范标准：
      - 判断条件使用 len（上下文输入总长度），而非会被自动扣减的 p
      - 必须由 tier("标签名", 公式) 函数包裹，用于审计与日志记录档位
      - 变量规范：p(输入), c(补全), cr(缓存读), cc(缓存创建/写), ai(音频输入), ao(音频输出), img_o(图片输出)
      - 单价为官方 $/1M tokens 真实价格，不需要且严禁外层除以 1000000
    示例：
      - 单档模型：tier("standard", p * 4 + c * 20 + cr * 0.2)
      - 多档阶梯：len <= 272000 ? tier("0_272k", p * 4 + c * 20 + cr * 0.4 + cc * 5) : tier("272k_plus", p * 8 + c * 30 + cr * 0.8 + cc * 10)
    """
    currency = raw_price.get("cur", "USD")
    rate = CNY_TO_USD if currency == "CNY" else 1.0

    def build_tier_expr(price_cfg: Dict[str, Any]) -> str:
        p_val = price_cfg["in"] * rate
        c_val = price_cfg["out"] * rate
        cr_val = price_cfg.get("cache", 0.0) * rate
        cc_val = price_cfg.get("cache_write", 0.0) * rate
        ai_val = price_cfg.get("audio_in", 0.0) * rate
        ao_val = price_cfg.get("audio_out", 0.0) * rate
        img_o_val = price_cfg.get("image_out", 0.0) * rate

        parts = [f"p * {fmt_num(p_val)}", f"c * {fmt_num(c_val)}"]
        if cr_val > 0:
            parts.append(f"cr * {fmt_num(cr_val)}")
        if cc_val > 0:
            parts.append(f"cc * {fmt_num(cc_val)}")
        if ai_val > 0:
            parts.append(f"ai * {fmt_num(ai_val)}")
        if ao_val > 0:
            parts.append(f"ao * {fmt_num(ao_val)}")
        if img_o_val > 0:
            parts.append(f"img_o * {fmt_num(img_o_val)}")
        return " + ".join(parts)

    cost1 = build_tier_expr(raw_price)

    tier = raw_price.get("tier")
    if not tier:
        return f'tier("standard", {cost1})'

    threshold = tier["threshold"]
    t_k = int(threshold / 1000)
    tier1_name = f"0_{t_k}k"
    tier2_name = f"{t_k}k_plus"

    cost2 = build_tier_expr(tier)

    return f'len <= {threshold} ? tier("{tier1_name}", {cost1}) : tier("{tier2_name}", {cost2})'


def main():
    parser = argparse.ArgumentParser(description="New API 价格同步工具")
    parser.add_argument("--provider", type=str, default=None, help="仅测试或更新指定的厂商（例如 DeepSeek, OpenAI 等）")
    parser.add_argument("--with-external", action="store_true", help="是否拉取外部全部开源库模型（默认关闭，保持纯净）")
    args = parser.parse_args()

    target_provider = args.provider.lower() if args.provider else None

    print("🚀 启动 New API 价格同步工具 (pricing-sync)...")
    providers = load_json(PROVIDERS_FILE, [])
    if target_provider:
        print(f"🎯 单厂商测试模式: [{args.provider}]")
    else:
        print(f"📦 官方核心厂商模式 (已配置厂商: {len(providers)} 家)")
        for p in providers:
            print(f"  🌐 官网数据源: {p.get('provider')} -> {p.get('url')}")
    print(f"💵 汇率基准: 1 USD = {DEFAULT_USD_TO_CNY} RMB")

    # 1. 过滤模型池
    models_to_process = {}
    for model_name, info in OFFICIAL_MODELS.items():
        if target_provider:
            if info.get("provider", "").lower() == target_provider:
                models_to_process[model_name] = info
        else:
            models_to_process[model_name] = info

    if target_provider and not models_to_process:
        print(f"⚠️ 未找到厂商 [{args.provider}] 的内置模型！支持的厂商名称有:")
        available_providers = set(i.get("provider") for i in OFFICIAL_MODELS.values())
        for p in sorted(available_providers):
            print(f"  - {p}")
        return

    # 2. 计算各模型的比率与阶梯表达式
    model_ratio_map: Dict[str, float] = {}
    completion_ratio_map: Dict[str, float] = {}
    cache_ratio_map: Dict[str, float] = {}
    create_cache_ratio_map: Dict[str, float] = {}
    billing_mode_map: Dict[str, str] = {}
    billing_expr_map: Dict[str, str] = {}

    for model_name, raw in models_to_process.items():
        m_ratio, c_ratio, ca_ratio, cc_ratio = calculate_ratios(raw)
        model_ratio_map[model_name] = m_ratio
        if c_ratio > 0:
            completion_ratio_map[model_name] = c_ratio
        if ca_ratio > 0:
            cache_ratio_map[model_name] = ca_ratio
        if cc_ratio > 0:
            create_cache_ratio_map[model_name] = cc_ratio

        # 检查是否包含阶梯定义并生成表达式
        expr = generate_billing_expr(raw)
        if expr:
            billing_mode_map[model_name] = "tiered_expr"
            billing_expr_map[model_name] = expr

    # 3. 合并本地 overrides.json
    overrides = load_json(OVERRIDES_FILE, default={})
    model_price_map: Dict[str, float] = {}
    
    # 只有在全局模式下才写入通用按次计费模型，单厂商测试时保持绝对纯净
    if not target_provider:
        model_price_map = overrides.get("model_price", {})
        if "model_ratio" in overrides:
            model_ratio_map.update(overrides["model_ratio"])
        if "completion_ratio" in overrides:
            completion_ratio_map.update(overrides["completion_ratio"])
        if "cache_ratio" in overrides:
            cache_ratio_map.update(overrides["cache_ratio"])
        if "create_cache_ratio" in overrides:
            create_cache_ratio_map.update(overrides["create_cache_ratio"])
        if "billing_mode" in overrides:
            billing_mode_map.update(overrides["billing_mode"])
        if "billing_expr" in overrides:
            billing_expr_map.update(overrides["billing_expr"])

    # 4. 排序字典
    sorted_model_ratio = dict(sorted(model_ratio_map.items()))
    sorted_completion_ratio = dict(sorted(completion_ratio_map.items()))
    sorted_cache_ratio = dict(sorted(cache_ratio_map.items()))
    sorted_create_cache_ratio = dict(sorted(create_cache_ratio_map.items()))
    sorted_model_price = dict(sorted(model_price_map.items()))
    sorted_billing_mode = dict(sorted(billing_mode_map.items()))
    sorted_billing_expr = dict(sorted(billing_expr_map.items()))

    # 5. 构建标准输出载荷
    output_payload = {
        "success": True,
        "message": f"Updated at {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "data": {
            "model_ratio": sorted_model_ratio,
            "completion_ratio": sorted_completion_ratio,
            "cache_ratio": sorted_cache_ratio,
            "create_cache_ratio": sorted_create_cache_ratio,
            "model_price": sorted_model_price,
            "billing_mode": sorted_billing_mode,
            "billing_expr": sorted_billing_expr,
        }
    }

    # 6. 比对旧数据并输出差异简报
    old_data = load_json(OUTPUT_FILE, default={}).get("data", {})
    old_model_ratios = old_data.get("model_ratio", {})

    new_models = []
    changed_models = []

    for m, ratio in sorted_model_ratio.items():
        if m not in old_model_ratios:
            new_models.append((m, ratio))
        elif abs(old_model_ratios[m] - ratio) > 1e-6:
            changed_models.append((m, old_model_ratios[m], ratio))

    # 7. 写入结果文件
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, ensure_ascii=False, indent=2)

    multi_tier_exprs = {m: expr for m, expr in sorted_billing_expr.items() if "?" in expr}

    print(f"\n✅ 成功输出目标文件: {OUTPUT_FILE}")
    print(f"📊 统计总览: 当前保留按量模型 {len(sorted_model_ratio)} 个，表达式模型 {len(sorted_billing_expr)} 个（其中多档阶梯 {len(multi_tier_exprs)} 个），按次模型 {len(sorted_model_price)} 个")

    # 8. 打印核对简报
    print("\n" + "="*55)
    print("📋【模型价格与倍率清单 (默认/基础阶梯)】")
    print("="*55)
    for m, r in sorted_model_ratio.items():
        comp = sorted_completion_ratio.get(m, 1.0)
        cache_r = sorted_cache_ratio.get(m, 0.0)
        cache_w = sorted_create_cache_ratio.get(m, 0.0)
        mode = "[tiered_expr:multi]" if m in multi_tier_exprs else (f"[{sorted_billing_mode.get(m)}]" if m in sorted_billing_mode else "")
        cw_str = f"写: {cache_w:<6}" if cache_w > 0 else " "*11
        print(f"  * {m:<28} 输入: {r:<7} 补全: {comp:<6} 读: {cache_r:<6} {cw_str} {mode}")

    if multi_tier_exprs:
        print(f"\n⚡ [New API 多档阶梯计费表达式 ({len(multi_tier_exprs)} 个)]:")
        for m, expr in multi_tier_exprs.items():
            print(f"  ⚡ {m}:\n     -> {expr}")

    if sorted_model_price:
        print(f"\n🎁 [按次计费模型 ({len(sorted_model_price)} 个)]:")
        for m, price in sorted_model_price.items():
            print(f"  $ {m:<28} 单次价格: ${price}")

    print("="*55)
    print("💡 状态: 阶梯表达式与静态倍率双重支持已就绪！\n")


if __name__ == "__main__":
    main()
