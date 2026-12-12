import re
import time
import threading


def redact(content):
    """로그와 오류 알림에 포함될 수 있는 접속 정보와 토큰을 가린다."""
    text = re.sub(r"(?i)(://)[^/\s@]+@", r"\1***@", str(content))
    text = re.sub(r"(?i)(\b(?:password|passwd|token|api_key|authorization)\b[\x22']?\s*[:=]\s*)[^\r\n&]+", r"\1***", text)
    return re.sub(r"(?:bot)?\d{6,}:[\w-]{20,}", "***", text)


def currentTime():
    return "["+ time.strftime("%Y-%m-%d %H:%M:%S") + "]"

def currentThread():
    return "["+threading.current_thread().name+"]"

def info(content):
    print(f"{currentTime()}{currentThread()}[INFO] {redact(content)}")

def debug(content):
    print(f"{currentTime()}{currentThread()}[DEBUG] {redact(content)}")

def error(content):
    print(f"{currentTime()}{currentThread()}[ERROR] {redact(content)}")

def write(content):
    print(f"{currentTime()}{currentThread()}[WRITE] {redact(content)}")


if __name__ == "__main__":
    debug("test")



