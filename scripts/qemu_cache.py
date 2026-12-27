"""Εκτέλεση προγράμματος στον QEMU με το libcache.so και ανάγνωση της εξόδου.

Όλες οι εκτελέσεις γίνονται με κενό περιβάλλον (env={}): η εκκίνηση της libc
διατρέχει τις μεταβλητές περιβάλλοντος, οπότε το πλήθος εντολών θα εξαρτιόταν
από το shell του χρήστη και τα αποτελέσματα δεν θα αναπαράγονταν.
"""
import os
import subprocess
import tempfile

QEMU = os.environ.get("QEMU", "/opt/qemu/bin/qemu-aarch64")
PLUGINS = os.environ.get("QEMU_PLUGINS", "/opt/qemu/plugins")
KIB = 1024


def geometry(prefix, size, assoc, line):
    """Παράμετροι μιας cache για το plugin· prefix: 'd', 'i' ή 'l2'."""
    sets = size // (assoc * line)
    if sets * assoc * line != size or sets & (sets - 1):
        raise ValueError(f"{size}B/{assoc}-way/{line}B: τα sets δεν είναι δύναμη του 2")
    return f"{prefix}cachesize={size},{prefix}assoc={assoc},{prefix}blksize={line}"


def run_cache(command, l1d, l1i=(32 * KIB, 2, 64), l2=None, max_insts=None, limit=32):
    """Τρέχει την εντολή και επιστρέφει προσπελάσεις/misses.

    l1d, l1i, l2: (μέγεθος σε bytes, associativity, γραμμή).
    Το "by_pc" δίνει τα L1D misses ανά εντολή (τις `limit` χειρότερες): με αυτό
    ξεχωρίζουμε ποιος βρόχος του προγράμματος προκαλεί τα misses.
    """
    options = [geometry("d", *l1d), geometry("i", *l1i), f"limit={limit}"]
    if l2:
        options.append(geometry("l2", *l2))
    with tempfile.NamedTemporaryFile("r", suffix=".log") as log:
        cmd = [QEMU]
        if max_insts:
            cmd += ["-plugin", f"{PLUGINS}/libstoptrigger.so,icount={max_insts}"]
        cmd += ["-plugin", f"{PLUGINS}/libcache.so,{','.join(options)}",
                "-d", "plugin", "-D", log.name, *map(str, command)]
        subprocess.run(cmd, env={}, stdout=subprocess.DEVNULL, check=True)
        return parse(log.read())


def parse(text):
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("core #"))
    # core, d-acc, d-miss, d-rate, i-acc, i-miss, i-rate[, l2-acc, l2-miss, l2-rate]
    v = lines[start + 1].split()
    result = {"l1d_accesses": int(v[1]), "l1d_misses": int(v[2]),
              "l1i_accesses": int(v[4]), "l1i_misses": int(v[5])}
    if len(v) > 7:
        result |= {"l2_accesses": int(v[7]), "l2_misses": int(v[8])}
    by_pc = {}
    first = next(i for i, l in enumerate(lines) if l.startswith("address, data misses"))
    for line in lines[first + 1:]:
        if not line.startswith("0x"):
            break
        address, misses, instruction = line.split(", ", 2)
        by_pc[int(address.split()[0], 16)] = (int(misses), instruction)
    result["by_pc"] = by_pc
    return result
