import crawling as cr
from crawling_event_only import execute_crawl


def crawling(title, update_date, url):
    """상세 한 건을 독립된 브라우저에서 수집하고 실패 시에도 종료한다."""
    with cr.driver_session() as driver:
        return execute_crawl(driver, title, update_date, url)
