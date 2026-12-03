from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
from urllib.parse import urljoin, urlparse
from requests import Session, Response
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from schemas.novel import Novel

import logging
import time


class BaseScraper(ABC):
    def __init__(
        self,
        source_name: str,
        base_url: str,
        delay: float = 1.0,
        timeout: int = 20,
        max_retries: int = 3,
    ) -> None:
        self.source_name = source_name
        self.base_url = base_url.rstrip("/")
        self.delay = delay
        self.timeout = timeout
        self.max_retries = max_retries

        self.logger = logging.getLogger(f"scraper.{source_name}")
        self.session = self._create_session()

    def _create_session(self) -> Session:
        """Khởi tạo Session kèm cơ chế tự động retry và User-Agent mặc định."""
        session = Session()

        retry_strategy = Retry(
            total=self.max_retries,
            backoff_factor=1.5,  # Chờ 1.5s, 3s, 6s... giữa các lần lỗi
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS"],
            raise_on_status=False,
        )

        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
                "Referer": self.base_url,
            }
        )
        return session

    def fetch_page(self, url: str, params: Optional[Dict[str, Any]] = None) -> Optional[BeautifulSoup]:
        """Tải trang web có áp dụng rate-limit (delay) và trả về đối tượng BeautifulSoup."""
        full_url = url if bool(urlparse(url).netloc) else urljoin(self.base_url, url)

        try:
            time.sleep(self.delay)
            response: Response = self.session.get(
                full_url, params=params, timeout=self.timeout
            )
            response.raise_for_status()
            # Đảm bảo encoding chuẩn cho tiếng Việt / tiếng Trung / tiếng Anh
            response.encoding = response.apparent_encoding or "utf-8"
            return BeautifulSoup(response.text, "html.parser")
        except Exception as e:
            self.logger.error(f"[{self.source_name}] Lỗi khi tải {full_url}: {e}")
            return None

    def fetch_json(self, url: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """Hỗ trợ các trang load metadata hoặc reviews qua API ngầm (AJAX/JSON)."""
        full_url = url if bool(urlparse(url).netloc) else urljoin(self.base_url, url)

        try:
            time.sleep(self.delay)
            response = self.session.get(
                full_url,
                params=params,
                headers={"Accept": "application/json"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            self.logger.error(f"[{self.source_name}] Lỗi khi gọi API {full_url}: {e}")
            return None

    # =========================================================================
    # CÁC PHƯƠNG THỨC TRỪU TƯỢNG (Bắt buộc lớp con phải implement)
    # =========================================================================

    @abstractmethod
    def get_novel_urls(self, page: int = 1, **kwargs) -> List[str]:
        """Lấy danh sách URL các bộ truyện từ trang danh sách / bảng xếp hạng."""
        pass

    @abstractmethod
    def parse_metadata(self, soup: BeautifulSoup, url: str) -> Optional[Novel]:
        """
        Bóc tách thông tin cơ bản của truyện (tên, tác giả, thể loại, tags,
        trạng thái, số chương, điểm đánh giá, mô tả...) và map vào schema Novel.
        """
        pass

    # =========================================================================
    # XỬ LÝ REVIEWS (Tùy chọn - Không phải web nào cũng có)
    # =========================================================================

    def has_reviews(self) -> bool:
        """Ghi đè thành True ở lớp con nếu trang web hỗ trợ cào reviews."""
        return False

    def parse_reviews(self, soup: BeautifulSoup, novel_url: str) -> List[Dict[str, Any]]:
        """
        Lấy danh sách review của truyện.
        Mặc định trả về list rỗng nếu web không có review.
        Nếu web load review qua API riêng, lớp con có thể dùng self.fetch_json() bên trong hàm này.
        """
        return []

    # =========================================================================
    # LUỒNG THỰC THI CHÍNH (Template Method Pattern)
    # =========================================================================

    def scrape_novel(self, url: str) -> Optional[Novel]:
        """Hàm điều phối chính: Tải trang -> Parse Metadata -> Parse Reviews (nếu có)."""
        self.logger.info(f"[{self.source_name}] Đang cào dữ liệu: {url}")
        soup = self.fetch_page(url)
        if not soup:
            return None

        novel = self.parse_metadata(soup, url)
        if not novel:
            self.logger.warning(f"[{self.source_name}] Không thể bóc tách metadata từ: {url}")
            return None

        if self.has_reviews():
            try:
                reviews = self.parse_reviews(soup, url)
                # Gán reviews vào object Novel (tùy thuộc thiết kế Pydantic/dataclass của bạn)
                if hasattr(novel, "reviews"):
                    novel.reviews = reviews
            except Exception as e:
                self.logger.error(f"[{self.source_name}] Lỗi khi lấy reviews cho {url}: {e}")

        return novel

    def close(self) -> None:
        """Đóng session giải phóng tài nguyên."""
        self.session.close()
