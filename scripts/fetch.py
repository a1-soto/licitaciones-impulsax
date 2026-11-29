"""Reads the official open-data feeds and keeps every tender with a notice published on DAY.

Usage: python3 scripts/fetch.py data/day.json [CA_BUNDLE.pem]
Walks each ATOM feed backwards (rel="next") until entries are older than DAY. One request at a time.
"""
import json
import ssl
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

DAY = "2026-11-24"
BASE = "https://contrataciondelsectorpublico.gob.es/sindicacion/"
FEEDS = {
    "perfiles": BASE + "sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom",
    "agregadas": BASE + "sindicacion_1044/PlataformasAgregadasSinMenores.atom",
    "menores": BASE + "sindicacion_1143/contratosMenoresPerfilesContratantes.atom",
}
ATOM = "{http://www.w3.org/2005/Atom}"


def local(el):
    return el.tag.rsplit("}", 1)[-1]


def all_(el, *path):
    """Descendants matching a path of local names; the first step may be at any depth."""
    found = [e for e in el.iter() if local(e) == path[0]]
    for name in path[1:]:
        found = [c for e in found for c in e if local(c) == name]
    return found


def one(el, *path):
    found = all_(el, *path)
    return (found[0].text or "").strip() if found else None


def parse(entry, feed):
    status = next(c for c in entry if local(c) == "ContractFolderStatus")
    lots = [c for c in status if local(c) == "ProcurementProjectLot"]
    project = next((c for c in status if local(c) == "ProcurementProject"), status)
    notices = [(one(n, "NoticeTypeCode"), one(m, "PublicationMediaName"), d.text)
               for n in all_(status, "ValidNoticeInfo")
               for m in all_(n, "AdditionalPublicationStatus")
               for d in all_(m, "IssueDate")]
    docs = [{"kind": kind, "name": one(d, "ID"), "url": one(d, "URI")}
            for tag, kind in (("LegalDocumentReference", "PCAP"), ("TechnicalDocumentReference", "PPT"),
                              ("AdditionalDocumentReference", "otro"), ("GeneralDocument", "otro"))
            for d in all_(status, tag)]
    budget = next((c for c in project if local(c) == "BudgetAmount"), project)
    return {
        "feed": feed,
        "id": entry.findtext(ATOM + "id"),
        "updated": entry.findtext(ATOM + "updated"),
        "link": entry.find(ATOM + "link").get("href"),
        "title": entry.findtext(ATOM + "title"),
        "expediente": one(status, "ContractFolderID"),
        "status": one(status, "ContractFolderStatusCode"),
        "organo": one(status, "LocatedContractingParty", "Party", "PartyName", "Name"),
        "type": one(project, "TypeCode"),
        "cpv": [e.text for e in all_(status, "ItemClassificationCode")],
        "estimated": one(budget, "EstimatedOverallContractAmount"),
        "with_tax": one(budget, "TotalAmount"),
        "without_tax": one(budget, "TaxExclusiveAmount"),
        "duration": [(e.text, e.get("unitCode")) for e in all_(project, "DurationMeasure")],
        "start_end": [one(project, "PlannedPeriod", "StartDate"), one(project, "PlannedPeriod", "EndDate")],
        "extension": one(project, "ContractExtension", "OptionsDescription"),
        "place": one(project, "CountrySubentity"),
        "lots": [{"id": one(l, "ID"), "name": one(l, "ProcurementProject", "Name"),
                  "without_tax": one(l, "TaxExclusiveAmount"),
                  "cpv": [e.text for e in all_(l, "ItemClassificationCode")]} for l in lots],
        "criteria": [{"lot": None, "text": one(c, "Description"), "points": one(c, "WeightNumeric")}
                     for c in all_(status, "AwardingCriteria")],
        "deadline": [one(status, "TenderSubmissionDeadlinePeriod", "EndDate"),
                     one(status, "TenderSubmissionDeadlinePeriod", "EndTime")],
        "submission": one(status, "TenderingProcess", "SubmissionMethodCode"),
        "procedure": one(status, "TenderingProcess", "ProcedureCode"),
        "notices": notices,
        "documents": docs,
    }


def read(feed, url, context):
    kept, pages, seen = {}, 0, 0
    while url:
        req = urllib.request.Request(url, headers={"User-Agent": "licitaciones-script/1.0 (open data reader)"})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=180, context=context) as r:
                    root = ET.fromstring(r.read())
                break
            except OSError:
                if attempt == 2:
                    raise  # an incomplete walk must fail loudly, never produce a short list
                time.sleep(5)
        pages += 1
        entries = root.findall(ATOM + "entry")
        for entry in entries:
            seen += 1
            if entry.findtext(ATOM + "updated")[:10] < DAY:
                continue
            item = parse(entry, feed)
            previous = kept.get(item["id"])
            if not previous or item["updated"] > previous["updated"]:
                kept[item["id"]] = item
        oldest = min((e.findtext(ATOM + "updated") for e in entries), default="9999")
        print(f"{feed} page {pages}: {len(entries)} entries, oldest {oldest[:16]}", flush=True)
        if entries and max(e.findtext(ATOM + "updated") for e in entries)[:10] < DAY:
            break
        url = next((l.get("href") for l in root.findall(ATOM + "link") if l.get("rel") == "next"), None)
        time.sleep(1)
    else:
        raise RuntimeError(f"{feed}: feed ended before reaching {DAY}")
    day = [i for i in kept.values() if any(d == DAY for _, _, d in i["notices"])]
    print(f"{feed}: {pages} pages, {seen} entries read, {len(kept)} updated since {DAY}, {len(day)} with a notice that day")
    # Only tender notices and specifications are saved; the count covers every notice type.
    tenders = [i for i in day if any(t in ("DOC_CN", "DOC_CD") and d == DAY for t, _, d in i["notices"])]
    return tenders, {"pages": pages, "entries_read": seen, "updated_since_day": len(kept), "with_notice_that_day": len(day)}


if __name__ == "__main__":
    context = ssl.create_default_context(cafile=sys.argv[2] if len(sys.argv) > 2 else None)
    items, stats = [], {}
    for feed, url in FEEDS.items():
        day, stats[feed] = read(feed, url, context)
        items += day
    json.dump({"day": DAY, "stats": stats, "items": items}, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(items)} tenders saved to {sys.argv[1]}")
