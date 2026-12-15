"""Check that the bootloader messages are identical in every T26 DBC and that their IDs stay reserved.

Run from the repository root: python check_bootloader_dbc.py
"""
import sys

import cantools

DBCS = ["data_t26.dbc", "autonomous_t26.dbc", "powertrain_t26.dbc"]
RESERVED = range(0x09, 0x14)  # 0x09-0x0C used, 0x0D-0x13 reserved for the bootloader


def describe(db):
    """Everything that must match across DBCs: bootloader messages, their signals and the value tables."""
    messages = {}
    for m in db.messages:
        if not m.name.startswith("Bootloader_"):
            continue
        signals = sorted(
            (s.name, s.start, s.length, s.byte_order, s.is_signed, s.scale, s.offset,
             s.is_multiplexer, tuple(s.multiplexer_ids or ()),
             tuple(sorted((int(k), str(v)) for k, v in (s.choices or {}).items())))
            for s in m.signals)
        messages[m.name] = (m.frame_id, m.length, tuple(sorted(m.senders)), tuple(signals))
    tables = {k: v for k, v in db.dbc.value_tables.items() if k.startswith("Bootloader_")} if db.dbc else {}
    return messages, {k: tuple(sorted((int(a), str(b)) for a, b in v.items())) for k, v in tables.items()}


def problems(dbs):
    """dbs: {file name: cantools database}. Returns a list of human-readable problems."""
    found = []
    ref_name, ref = next(iter(dbs.items()))
    ref_desc = describe(ref)
    if not ref_desc[0]:
        found.append(f"{ref_name}: no Bootloader_* messages")
    for name, db in dbs.items():
        if describe(db) != ref_desc:
            found.append(f"{name}: Bootloader_* messages or value tables differ from {ref_name}")
        for m in db.messages:
            if m.frame_id in RESERVED and not m.is_extended_frame and not m.name.startswith("Bootloader_"):
                found.append(f"{name}: {m.name} uses reserved bootloader ID 0x{m.frame_id:02X}")
    return found


def _self_test(dbs):
    # A changed signal must be reported; guards against describe() silently ignoring fields.
    import copy
    changed = copy.deepcopy(dbs)
    db = next(iter(changed.values()))
    db.get_message_by_name("Bootloader_Firmware_Data").get_signal_by_name("Offset").length = 16
    assert problems(changed), "self-test: changed signal not detected"


def main():
    dbs = {}
    for name in DBCS:
        try:
            dbs[name] = cantools.database.load_file(name, strict=True)
        except Exception as e:  # cantools raises several types; report which file failed
            print(f"Cannot parse {name}: {e}")
            return 1
    _self_test(dbs)
    found = problems(dbs)
    for p in found:
        print(p)
    if not found:
        print(f"Bootloader messages identical in {len(DBCS)} DBCs; IDs 0x09-0x13 reserved.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
