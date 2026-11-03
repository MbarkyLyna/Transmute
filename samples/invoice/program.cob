       IDENTIFICATION DIVISION.
       PROGRAM-ID. INVOICE.
      * Invoice calculation: gross, discount, 19% VAT, total.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-QTY        PIC 9(4).
       01 WS-PRICE      PIC 9(5)V99.
       01 WS-DISC-PCT   PIC 9(2)V9.
       01 WS-GROSS      PIC 9(7)V99.
       01 WS-DISC       PIC 9(7)V99.
       01 WS-NET        PIC 9(7)V99.
       01 WS-TAX        PIC 9(7)V99.
       01 WS-TOTAL      PIC 9(7)V99.
       01 WS-OUT        PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-INPUT
           PERFORM COMPUTE-AMOUNTS
           PERFORM PRINT-RESULT
           STOP RUN.
       READ-INPUT.
           ACCEPT WS-QTY
           ACCEPT WS-PRICE
           ACCEPT WS-DISC-PCT.
       COMPUTE-AMOUNTS.
           COMPUTE WS-GROSS = WS-QTY * WS-PRICE
               ON SIZE ERROR PERFORM FAIL-OVERFLOW
           END-COMPUTE
           COMPUTE WS-DISC ROUNDED = WS-GROSS * WS-DISC-PCT / 100
           COMPUTE WS-NET = WS-GROSS - WS-DISC
           COMPUTE WS-TAX ROUNDED = WS-NET * 0.19
           COMPUTE WS-TOTAL = WS-NET + WS-TAX.
       PRINT-RESULT.
           MOVE WS-GROSS TO WS-OUT
           DISPLAY "GROSS:    " WS-OUT
           MOVE WS-DISC TO WS-OUT
           DISPLAY "DISCOUNT: " WS-OUT
           MOVE WS-NET TO WS-OUT
           DISPLAY "NET:      " WS-OUT
           MOVE WS-TAX TO WS-OUT
           DISPLAY "VAT 19%:  " WS-OUT
           MOVE WS-TOTAL TO WS-OUT
           DISPLAY "TOTAL:    " WS-OUT.
       FAIL-OVERFLOW.
           DISPLAY "ERROR: GROSS OVERFLOW"
           STOP RUN.
       LEGACY-REPORT.
           DISPLAY "UNUSED LEGACY REPORT".
