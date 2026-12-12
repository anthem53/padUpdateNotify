import schedule
import threading
import log


class Scheduler(threading.Thread):
    def __init__(self, isDebug=False):
        super().__init__(name="Scheduler")
        self.taskList = []
        self.isDebug = isDebug
        self._scheduler = schedule.Scheduler()
        self._stop_requested = threading.Event()
        self.finished = threading.Event()
        self.failed = False

    def setScheduleTask(self, name, job, period):
        self.taskList.append((name, job, period))

    def _run_job(self, name, job):
        """같은 시각의 다른 작업으로 넘어가도록 개별 작업의 예외를 격리한다."""
        if not self.status:
            return
        try:
            if job() is False:
                log.error(f"{name} 작업 실패")
            else:
                log.info(f"{name} 작업 완료")
        except Exception as error:
            log.error(f"{name} 실행 오류: {type(error).__name__}")

    def run(self):
        try:
            for name, job, period in self.taskList:
                timer = self._scheduler.every()
                interval = timer.minutes if self.isDebug else timer.day.at(period)
                interval.do(self._run_job, name, job)
                log.info(f"{name} 예약 시작 ({'매분' if self.isDebug else period})")
            while self.status:
                self._scheduler.run_pending()
                self._stop_requested.wait(1)
        except Exception as error:
            self.failed = True
            log.error(f"스케줄러 실행 실패: {type(error).__name__}")
        finally:
            self._scheduler.clear()
            self.finished.set()

    @property
    def status(self):
        return not self._stop_requested.is_set()

    def setStatus(self, status: bool):
        if status:
            self._stop_requested.clear()
        else:
            self._stop_requested.set()


if __name__ == "__main__":
    
    print("test start")
    worker = Scheduler()
    worker.setScheduleTask("test", lambda : print("test"),"18:00")
    worker.setScheduleTask("test2", lambda : print("test2"),"18:00")
    worker.setScheduleTask("test3", lambda : print("test3"),"18:00")
    
    worker.run()
    print("test end")