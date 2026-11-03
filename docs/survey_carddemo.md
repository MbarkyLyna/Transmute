Analyzed 31 programs in 0.48s.

| program | lines (incl. copybooks) | paragraphs | data items | unreachable | unresolved COPY | verdict | blocking constructs |
|---|---|---|---|---|---|---|---|
| CBACT01C.cbl | 500 | 17 | 116 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification |
| CBACT02C.cbl | 191 | 6 | 30 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification |
| CBACT03C.cbl | 188 | 6 | 27 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification |
| CBACT04C.cbl | 725 | 23 | 138 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification, intrinsic FUNCTION |
| CBCUS01C.cbl | 203 | 6 | 42 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification |
| CBEXPORT.cbl | 771 | 21 | 175 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, ACCEPT FROM DATE/TIME |
| CBIMPORT.cbl | 676 | 16 | 173 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification, intrinsic FUNCTION |
| CBSTM03A.CBL | 1015 | 26 | 224 | 0 | 0 | blocked | CALL external module, REDEFINES |
| CBSTM03B.CBL | 230 | 14 | 39 | 0 | 0 | blocked | INDEXED/RELATIVE file |
| CBTRN01C.cbl | 601 | 18 | 132 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification |
| CBTRN02C.cbl | 812 | 27 | 148 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification, intrinsic FUNCTION |
| CBTRN03C.cbl | 771 | 27 | 139 | 0 | 0 | blocked | INDEXED/RELATIVE file, CALL external module, REDEFINES, reference modification, intrinsic FUNCTION |
| COACTUPC.cbl | 5863 | 85 | 742 | 1 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COACTVWC.cbl | 1264 | 35 | 258 | 5 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COADM01C.cbl | 526 | 8 | 121 | 1 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COBIL00C.cbl | 773 | 16 | 142 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COBSWAIT.cbl | 41 | 1 | 2 | 0 | 0 | blocked | CALL external module |
| COCRDLIC.cbl | 1694 | 39 | 247 | 4 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COCRDSLC.cbl | 1181 | 34 | 237 | 3 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COCRDUPC.cbl | 1854 | 45 | 322 | 1 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COMEN01C.cbl | 585 | 7 | 148 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| CORPT00C.cbl | 821 | 10 | 168 | 0 | 3 | blocked | EXEC CICS, CALL external module, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COSGN00C.cbl | 437 | 6 | 93 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COTRN00C.cbl | 871 | 16 | 119 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COTRN01C.cbl | 502 | 9 | 113 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COTRN02C.cbl | 984 | 18 | 149 | 0 | 3 | blocked | EXEC CICS, CALL external module, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COUSR00C.cbl | 872 | 16 | 118 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COUSR01C.cbl | 476 | 9 | 91 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COUSR02C.cbl | 591 | 11 | 103 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| COUSR03C.cbl | 536 | 11 | 103 | 0 | 3 | blocked | EXEC CICS, REDEFINES, OCCURS DEPENDING ON, reference modification, intrinsic FUNCTION |
| CSUTLDTC.cbl | 157 | 3 | 48 | 0 | 0 | blocked | CALL external module, REDEFINES, OCCURS DEPENDING ON |

Verdicts: blocked=31

| construct | severity | programs using it |
|---|---|---|
| EXEC CICS | blocker | 17/31 |
| CALL external module | blocker | 15/31 |
| INDEXED/RELATIVE file | blocker | 11/31 |
| REDEFINES | runtime-gap | 29/31 |
| reference modification | runtime-gap | 26/31 |
| intrinsic FUNCTION | runtime-gap | 21/31 |
| OCCURS DEPENDING ON | runtime-gap | 18/31 |
| ACCEPT FROM DATE/TIME | runtime-gap | 1/31 |
| level-88 conditions | model-handled | 30/31 |
| INITIALIZE | model-handled | 21/31 |
| SEARCH/SET index | model-handled | 18/31 |
| STRING/UNSTRING/INSPECT | model-handled | 16/31 |
