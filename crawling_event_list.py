from datetime import date

import crawling as cr
from crawling_event import EVENT_URL, load_event_items


def crawling(exception_words=(), is_debug=False):
    """목록 브라우저를 닫고 상세 수집에 필요한 제목, 등록일, 링크만 반환한다."""
    with cr.driver_session() as driver:
        items = load_event_items(driver, EVENT_URL, is_debug)

    if not items:
        raise ValueError("이벤트 목록을 확인할 수 없습니다.")

    targets = [
        (title, date.fromisoformat(published), url)
        for title, published, url in items
        if not any(word in title for word in exception_words)
    ]
    if not targets:
        raise ValueError("모든 이벤트가 제외어에 해당합니다.")
    return targets
