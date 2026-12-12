import argparse

import crawling_event_detail
import crawling_event_list
import log
import task_event_origin
import telegram_notify as tn


def notify_event_job(is_debug=False, *, send_notifications=True):
    """브라우저를 분리해 수집한 결과를 기존 이벤트 동기화 및 알림 작업에 전달한다."""
    return task_event_origin.notify_event_job(
        is_debug, crawler=crawl_events, send_notifications=send_notifications
    )


def crawl_events(exception_words, is_debug=False):
    """목록과 각 상세 페이지를 독립적으로 수집한다."""
    targets = crawling_event_list.crawling(exception_words, is_debug)
    result = []
    for index, (title, update_date, url) in enumerate(targets, start=1):
        log.info(f"[{index}/{len(targets)}] {title} ({update_date}) {url}")
        event = crawling_event_detail.crawling(title, update_date, url)
        start, end = event[2:4]
        if start is None or end is None:
            log.info("본문 수집 완료, 기간 미확정")
        else:
            log.info(f"이벤트 기간 {start} ~ {end}")
        result.append(event)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="기본 실행 시 개발 DB를 갱신하고 텔레그램 알림을 보냅니다.")
    parser.add_argument("--production", action="store_true",
                        help="운영 DB를 갱신하고 기존 메일 및 텔레그램 발송 규칙을 적용합니다.")
    args = parser.parse_args()
    tn.start_telegram_loop()
    try:
        if not notify_event_job(is_debug=not args.production):
            raise SystemExit(1)
    finally:
        tn.stop_telegram_loop()
