from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException

# Chrome driver 자동 업데이트
from webdriver_manager.chrome import ChromeDriverManager 

# 페이지 로딩 기다리기
from selenium.webdriver.support.wait import WebDriverWait 
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

# cloudflare 우회
from selenium_stealth import stealth

import time
import log
from contextlib import contextmanager

PAGE_LOAD_TIMEOUT_SECONDS = 30
CONTENT_TIMEOUT_SECONDS = 10

# 전역으로 변수 선언.
driver = None

# 셀레니움 드라이브 초기화
def init_driver(*, network_logging=False):
    driver = None
    # 브라우저 꺼짐 방지
    chrome_options = Options()
    chrome_options.add_experimental_option("detach", True) # 자동으로 안꺼지는 옵션
    chrome_options.add_argument("--incognito") #시크릿 모드의 브라우저가 실행됩니다.
    #chrome_options.add_argument("--headless") # 디스플레이 없는 환경이라 이거 필수
    chrome_options.add_argument("--no-sandbox") # 이거 없으면 셀레니움에서 경고를 보냄.
    chrome_options.add_argument("--disable-dev-shm-usage"); #/deb/shm 디렉토리를 사용하지 않음. 이 디렉토리는 공유 메모리를 담당하는 부분이다.
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])  # 콘솔로그 출력 안하게
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])  # 자동화 제어 메시지 제거
    chrome_options.add_experimental_option("useAutomationExtension", False)  # 자동화 확장기능 비활성화
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')  # 자동화 탐지 회피
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    if network_logging:
        chrome_options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

    service = Service(executable_path=ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options = chrome_options)
    stealth(driver,
        languages=["en-US", "en"],
        vendor="Google Inc.",
        platform="Win64",
        webgl_vendor="Intel Inc.",
        renderer="Intel Iris OpenGL Engine",
        fix_hairline=True,
        )
    try:
        driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT_SECONDS)
    except Exception:
        _quit_after_failure(driver)
        raise

    return driver

# 이동하려는 해당 웹페이지 주소 할당
def move(driver, url):
    try:
        driver.get(url)
    except TimeoutException as error:
        log.error(f"페이지 이동 시간 초과 ({PAGE_LOAD_TIMEOUT_SECONDS}초), 요청 URL: {url}, 오류: {error.msg}")
        raise
    
#뒤로가기 
def back(driver):
    driver.back()
    
# 새로고침
def refresh(driver):
    driver.refresh()
    
# 앞으로가기
def forward(driver):
    driver.forward()

# 주어진 xpath에 해당하는 요소 가져옴.
def getElementByXpath(driver, xpath):
    elem = driver.find_element(By.XPATH,xpath)
    return elem
    
# 주어진 태그네임에 해당하는 모든 요소를 리스트로 반환
def getElementsByTagName(driver, tagName):
    elements = driver.find_elements(By.TAG_NAME, tagName)
    return elements

# 특정 요소의 특정 태그를 가진 자식 요소를 획득
def getChildElmentByTagName(parent, tagName):
    children = parent.find_elements(By.TAG_NAME, tagName)
    return children

# 해당 드라이버의 page_source 획득
def getDriverPageSource(driver):
    return driver.page_source

# 해당 시간 기다림.
def waitTag(driver, tagName):
    wait_for_content(driver, EC.presence_of_element_located((By.TAG_NAME, tagName)), stage=f"{tagName} 요소 대기")
    time.sleep(1)


def wait_for_content(driver, condition, *, stage, url=None, timeout=CONTENT_TIMEOUT_SECONDS):
    """페이지별 준비 조건을 기다리고 조건이 반환한 값을 돌려준다."""
    try:
        return WebDriverWait(
            driver, timeout, ignored_exceptions=(StaleElementReferenceException,)
        ).until(condition)
    except TimeoutException as error:
        log.error(f"{stage} 시간 초과 ({timeout}초), 요청 URL: {url or '미지정'}, 오류: {error.msg}")
        raise

# 정말 고정된 초 동안 기다림. driver는 사용하지 않으나 다른 함수와 동일한 매개변수 구조를 위해 삽입.
def waitSecond(driver, second):
    time.sleep(second)
    
# 해당 크롤링 드라이버 종료. 크롤링 로직 종료시 반드시 호출 해야함.
def quit(driver):
    driver.quit()


def _quit_after_failure(driver):
    try:
        quit(driver)
    except Exception as error:
        log.error(f"크롤링 실패 후 브라우저 종료 중 오류: {error}")


@contextmanager
def driver_session(*, network_logging=False):
    """수집이 끝나면 드라이버를 종료하고 수집 실패의 원인을 보존한다."""
    session = init_driver(network_logging=network_logging)
    try:
        yield session
    except BaseException:
        _quit_after_failure(session)
        raise
    else:
        quit(session)


def crawlTest(*, check_notice=True):
    """드라이버 초기화는 필수지만 공지 접근 실패는 이벤트 실행을 막지 않는다."""
    try:
        with driver_session(network_logging=check_notice) as driver:
            log.info("브라우저 초기화 완료")
            if check_notice:
                from crawling_notice import load_notice_rows

                try:
                    rows = load_notice_rows(driver)
                    log.info(f"공지 목록 접근 확인 ({len(rows)}건)")
                except Exception as error:
                    log.error(f"공지 목록 점검 실패, 예약 시 다시 조회합니다. ({type(error).__name__})")
    except Exception as error:
        log.error(f"브라우저 시작 또는 종료 실패: {type(error).__name__}")
        raise
