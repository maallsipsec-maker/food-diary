# Közös tesztsegéd. Az összesítő kártyái alapból össze vannak csukva; a régebbi tesztek a tartalmukat
# nézik, ezért induláskor mindet kinyitják (a nyitott állapotot az app a localStorage-ban tartja).
FOLDS = ("phases", "food", "alg", "src", "trig", "tags", "data", "howto")
OPEN_FOLDS = "try{" + "".join("localStorage.setItem('fold:%s','1');" % k for k in FOLDS) + "}catch(_){}"

# A napló alapból csak a mai napot mutatja kinyitva; a régebbi tesztek minden napot látni akarnak.
OPEN_FOLDS += "try{localStorage.setItem('naplo.allDays','1');}catch(_){}"
