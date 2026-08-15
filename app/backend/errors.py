"""Kullanıcı dostu, tiplenmiş hata katmanı.

Şartname §4.2: teknik hata kodları asla ham haliyle kullanıcıya gösterilmez.
Her hata; kullanıcı mesajı + teknik ayrıntı + önerilen aksiyon taşır.
"""
from __future__ import annotations


class PdfToolError(Exception):
    """Tüm araç hatalarının temel sınıfı."""

    code = "internal_error"
    user_message = "İşlem sırasında beklenmeyen bir hata oluştu."

    def __init__(self, detail: str = "", user_message: str | None = None):
        self.detail = detail
        if user_message:
            self.user_message = user_message
        super().__init__(self.user_message)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "message": self.user_message,
            "detail": self.detail,
        }


class FileNotFoundOrUnreadable(PdfToolError):
    code = "file_not_found"
    user_message = "Dosya bulunamadı veya okunamıyor. Dosyanın taşınmadığından ve erişim izniniz olduğundan emin olun."


class CorruptPdfError(PdfToolError):
    code = "corrupt_pdf"
    user_message = "PDF işlenemedi. Dosya bozuk görünüyor — 'PDF Onar' aracını deneyebilirsiniz."


class EncryptedPdfError(PdfToolError):
    code = "encrypted_pdf"
    user_message = "Bu PDF parola korumalı. Devam etmek için parolayı girin veya 'Kilit Aç' aracını kullanın."


class WrongPasswordError(PdfToolError):
    code = "wrong_password"
    user_message = "Girilen parola hatalı. Lütfen tekrar deneyin."


class InvalidRangeError(PdfToolError):
    code = "invalid_range"
    user_message = "Sayfa aralığı geçersiz. Örnek format: 1-3, 5, 7-12"


class MissingDependencyError(PdfToolError):
    code = "missing_dependency"
    user_message = "Bu özellik için gerekli bir bileşen bulunamadı."

    def __init__(self, dependency: str, hint: str = "", detail: str = ""):
        self.dependency = dependency
        self.hint = hint
        msg = f"Bu özellik için '{dependency}' bileşeni gerekli ancak sistemde bulunamadı."
        if hint:
            msg += f" {hint}"
        super().__init__(detail=detail or msg, user_message=msg)

    def to_dict(self) -> dict:
        d = super().to_dict()
        d["dependency"] = self.dependency
        d["hint"] = self.hint
        return d


class UnsupportedFormatError(PdfToolError):
    code = "unsupported_format"
    user_message = "Bu dosya biçimi desteklenmiyor."


class CancelledError(PdfToolError):
    code = "cancelled"
    user_message = "İşlem iptal edildi."


class NoTextLayerError(PdfToolError):
    code = "no_text_layer"
    user_message = "Bu PDF'te metin katmanı yok (taranmış görünüyor). Önce OCR aracını kullanın."


def user_friendly(exc: Exception) -> PdfToolError:
    """Herhangi bir istisnayı kullanıcı dostu bir PdfToolError'a çevirir."""
    if isinstance(exc, PdfToolError):
        return exc
    text = str(exc)
    lowered = text.lower()
    if "password" in lowered or "encrypted" in lowered:
        return EncryptedPdfError(detail=text)
    if "no such file" in lowered or "cannot open" in lowered or "not found" in lowered:
        return FileNotFoundOrUnreadable(detail=text)
    if "damaged" in lowered or "corrupt" in lowered or "xref" in lowered or "repair" in lowered:
        return CorruptPdfError(detail=text)
    return PdfToolError(detail=text)
