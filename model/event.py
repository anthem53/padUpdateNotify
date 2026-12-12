class Event:
    def __init__(self, name, link=None, status=None, startDate=None, endDate=None, updateDate=None):
        if isinstance(name, (tuple, list)):
            if len(name) != 6:
                raise ValueError("이벤트 DB 행은 6개 컬럼이어야 합니다.")
            name, link, status, startDate, endDate, updateDate = name

        self.name = name
        self.link = link
        self.status = status
        self.startDate = startDate
        self.endDate = endDate
        self.updateDate = updateDate
