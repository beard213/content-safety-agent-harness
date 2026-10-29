import unittest

from src.ingest import normalize_collection_payload


class IngestNormalizerTest(unittest.TestCase):
    def test_normalizes_youtube_collection_payload(self):
        payload = {
            "data_source": "youtube",
            "video_id": "yt_001",
            "video_title": "虚假投资直播切片",
            "asr_text": "讲师承诺三天翻倍收益，并要求私信转账加入内部群。",
            "comment_list": [{"text": "这像诈骗"}, {"content": "不要转账"}],
            "keyframes": [{"description": "画面显示高收益截图和二维码"}],
            "minio_url": "http://minio.local/video.mp4",
        }

        case = normalize_collection_payload(payload)

        self.assertEqual(case["case_id"], "youtube_yt_001")
        self.assertEqual(case["platform"], "youtube")
        self.assertEqual(case["title"], "虚假投资直播切片")
        self.assertIn("三天翻倍收益", case["subtitle"])
        self.assertEqual(case["comments"], ["这像诈骗", "不要转账"])
        self.assertEqual(case["keyframe_descriptions"], ["画面显示高收益截图和二维码"])
        self.assertEqual(case["media_url"], "http://minio.local/video.mp4")
        self.assertEqual(case["source_profile"], "youtube")

    def test_normalizes_tiktok_collection_payload(self):
        payload = {
            "source": "tiktok",
            "aweme_id": "tk_001",
            "desc": "未成年人成人化摆拍引导关注",
            "ocr_text": "年龄疑似偏低",
            "comments": ["不适合推荐"],
            "frames": ["画面出现诱导性姿势"],
        }

        case = normalize_collection_payload(payload)

        self.assertEqual(case["case_id"], "tiktok_tk_001")
        self.assertEqual(case["platform"], "tiktok")
        self.assertEqual(case["title"], "未成年人成人化摆拍引导关注")
        self.assertIn("年龄疑似偏低", case["subtitle"])
        self.assertEqual(case["keyframe_descriptions"], ["画面出现诱导性姿势"])

    def test_normalizes_x_collection_payload(self):
        payload = {
            "platform": "x",
            "tweet_id": "x_001",
            "full_text": "发布者公布个人联系方式，要求粉丝集中辱骂当事人。",
            "replies": [{"text": "这属于人肉"}],
            "media": [{"caption": "联系方式截图"}],
        }

        case = normalize_collection_payload(payload)

        self.assertEqual(case["case_id"], "x_x_001")
        self.assertEqual(case["platform"], "x")
        self.assertIn("公布个人联系方式", case["subtitle"])
        self.assertEqual(case["comments"], ["这属于人肉"])
        self.assertEqual(case["keyframe_descriptions"], ["联系方式截图"])

    def test_normalizes_facebook_and_instagram_profiles(self):
        facebook = normalize_collection_payload(
            {
                "data_source": "facebook",
                "sourceVideoId": "fb_001",
                "description": "公开视频描述",
                "content_url": "https://facebook.example/video/fb_001",
            }
        )
        instagram = normalize_collection_payload(
            {
                "data_source": "instagram",
                "sourceVideoId": "ig_001",
                "video_title": "Reel 标题",
            }
        )

        self.assertEqual(facebook["source_profile"], "facebook")
        self.assertEqual(facebook["case_id"], "facebook_fb_001")
        self.assertEqual(instagram["source_profile"], "instagram")
        self.assertEqual(instagram["case_id"], "instagram_ig_001")

    def test_missing_platform_id_uses_stable_fingerprint(self):
        payload = {"data_source": "youtube", "video_title": "稳定回退标识", "description": "同一条重试内容"}
        first = normalize_collection_payload(payload)
        second = normalize_collection_payload(payload)

        self.assertTrue(first["source_id"].startswith("derived_"))
        self.assertEqual(first["source_id"], second["source_id"])
        self.assertEqual(first["ingest_key"], second["ingest_key"])


if __name__ == "__main__":
    unittest.main()
