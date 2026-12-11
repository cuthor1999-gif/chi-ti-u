// Tạo bởi tools/make_voice.py — lời đọc và mốc thời gian (giây, tính từ đầu mỗi câu)
window.VOICE = {
 "voice": "Anh Khôi (VieNeu-TTS v3 Turbo)",
 "tempo": 1.1,
 "lines": {
  "title": {
   "file": "voice/vo_title.wav",
   "dur": 2.439,
   "text": "Không có la bàn? Hãy tìm hướng bằng các ngôi sao!",
   "a": {}
  },
  "s1": {
   "file": "voice/vo_s1.wav",
   "dur": 3.17,
   "text": "Bước một: tìm chòm Bắc Đẩu, bảy ngôi sao sáng xếp thành hình cái gáo.",
   "a": {
    "dip0": 0.5,
    "gao": 2.74
   }
  },
  "s2": {
   "file": "voice/vo_s2.wav",
   "dur": 3.629,
   "text": "Bước hai: nối hai sao ở mép ngoài gáo, rồi kéo dài thêm khoảng năm lần.",
   "a": {
    "ptr": 0.68,
    "ext0": 2.26,
    "ext1": 3.46
   }
  },
  "s3a": {
   "file": "voice/vo_s3a.wav",
   "dur": 3.037,
   "text": "Bước ba: đó là Sao Bắc Cực, gần như đứng yên, luôn chỉ hướng Bắc.",
   "a": {
    "polaris": 0.76,
    "dropN": 2.24,
    "markerN": 2.78
   }
  },
  "s3b": {
   "file": "voice/vo_s3b.wav",
   "dur": 2.201,
   "text": "Ở Việt Nam, nó chỉ cao một, hai nắm tay.",
   "a": {}
  },
  "s4": {
   "file": "voice/vo_s4.wav",
   "dur": 4.12,
   "text": "Bước bốn: hướng mặt về Sao Bắc Cực. Tay phải là Đông, tay trái là Tây, sau lưng là Nam.",
   "a": {
    "dirN": 1.0,
    "arms": 1.7,
    "dirE": 2.16,
    "dirW": 3.0,
    "dirS": 3.72
   }
  },
  "s5": {
   "file": "voice/vo_s5.wav",
   "dur": 4.731,
   "text": "Ở Nam bán cầu, tìm chòm Nam Thập Tự. Kéo dài trục dọc bốn lần rưỡi, gióng xuống là hướng Nam.",
   "a": {
    "cross": 1.38,
    "extS0": 2.14,
    "extS1": 3.62,
    "dropS": 3.72,
    "markerS": 4.42
   }
  },
  "outro": {
   "file": "voice/vo_outro.wav",
   "dur": 1.306,
   "text": "Lưu lại để dùng khi cần nhé!",
   "a": {}
  }
 }
};
