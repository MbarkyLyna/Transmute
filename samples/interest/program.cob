       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTEREST.
      * Compound interest, rounded every year, stops on overflow.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-PRINCIPAL  PIC 9(6)V99.
       01 WS-RATE       PIC 9(2)V99.
       01 WS-YEARS      PIC 9(2).
       01 WS-BAL        PIC 9(6)V99.
       01 WS-INT        PIC 9(6)V99.
       01 WS-YEAR       PIC 9(2) VALUE 0.
       01 WS-OUT        PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-INPUT
           MOVE WS-PRINCIPAL TO WS-BAL
           PERFORM YEAR-STEP UNTIL WS-YEAR >= WS-YEARS
           PERFORM PRINT-FINAL
           STOP RUN.
       READ-INPUT.
           ACCEPT WS-PRINCIPAL
           ACCEPT WS-RATE
           ACCEPT WS-YEARS.
       YEAR-STEP.
           ADD 1 TO WS-YEAR
           COMPUTE WS-INT ROUNDED = WS-BAL * WS-RATE / 100
           COMPUTE WS-BAL = WS-BAL + WS-INT
               ON SIZE ERROR PERFORM FAIL-OVERFLOW
           END-COMPUTE
           MOVE WS-BAL TO WS-OUT
           DISPLAY "YEAR " WS-YEAR " BALANCE " WS-OUT.
       FAIL-OVERFLOW.
           DISPLAY "OVERFLOW IN YEAR " WS-YEAR
           STOP RUN.
       PRINT-FINAL.
           DISPLAY "PRINCIPAL: " WS-PRINCIPAL
           DISPLAY "YEARS: " WS-YEARS
           MOVE WS-BAL TO WS-OUT
           DISPLAY "FINAL: " WS-OUT.
