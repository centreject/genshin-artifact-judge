"""이미지 파일 읽기·쓰기와 비율 좌표로 자르기."""

from pathlib import Path

import cv2
import numpy as np

# (왼쪽, 위, 오른쪽, 아래). 이미지 너비·높이에 대한 비율이라 해상도와 관계없이 쓴다.
Box = tuple[float, float, float, float]


def region(img: np.ndarray, box: Box) -> np.ndarray:
    """비율 영역의 뷰를 돌려준다. 복사본이 아니므로 고치면 원본도 바뀐다."""
    height, width = img.shape[:2]
    left, top, right, bottom = box
    return img[round(top * height) : round(bottom * height), round(left * width) : round(right * width)]


# cv2.imwrite/imread는 한글 경로에서 예외 없이 실패하므로 파일 입출력은 직접 한다.
def save_png(path: Path, img: np.ndarray, compression: int = 1) -> None:
    """compression은 0~9. 9는 파일이 가장 작지만 저장이 느리다."""
    ok, data = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, compression])
    if not ok:
        raise ValueError(f"PNG로 바꾸지 못했습니다: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def load_image(path: Path) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"이미지를 읽지 못했습니다: {path}")
    return img
