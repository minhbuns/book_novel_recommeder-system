
from abc import ABC, abstractmethod
from typing import Optional
from urllib.parse import urlparse
from requests import Session
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from schemas.novel import Novel

import logging
import time

class base_scraper(ABC):
    def __init__(self,
                source_name: str,
                base_url: str,
                delay: float = 1.0,
                timeout: int= 20) -> None:
        self.source_name = source_name
        self.base_url = base_url
        self.delay = delay
        self.timeout = timeout

        self.session = self._create_session()

        self.logger = logging.getLogger(source_name)
    
    def _create_session(self):
        pass