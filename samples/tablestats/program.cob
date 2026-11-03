       IDENTIFICATION DIVISION.
       PROGRAM-ID. TABLESTATS.
      * Reads up to 10 amounts, prints sum, max, average and remainder.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-N          PIC 9(2).
       01 WS-TABLE.
          05 WS-ITEM    PIC 9(5)V99 OCCURS 10 TIMES.
       01 WS-I          PIC 9(2).
       01 WS-SUM        PIC 9(7)V99.
       01 WS-MAX        PIC 9(5)V99.
       01 WS-AVG        PIC 9(7)V99.
       01 WS-AVGT       PIC 9(7)V99.
       01 WS-QUOT       PIC 9(7).
       01 WS-REM        PIC 9(2)V99.
       01 WS-OUT        PIC Z,ZZZ,ZZ9.99.
       01 WS-CNT        PIC Z9.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-INPUT
           IF WS-N = 0
               DISPLAY "NO DATA"
           ELSE
               PERFORM STATS
               PERFORM PRINT-RESULT
           END-IF
           STOP RUN.
       READ-INPUT.
           ACCEPT WS-N
           IF WS-N > 10
               MOVE 10 TO WS-N
           END-IF
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-N
               ACCEPT WS-ITEM(WS-I)
           END-PERFORM.
       STATS.
           MOVE 0 TO WS-SUM
           MOVE 0 TO WS-MAX
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-N
               ADD WS-ITEM(WS-I) TO WS-SUM
               IF WS-ITEM(WS-I) > WS-MAX
                   MOVE WS-ITEM(WS-I) TO WS-MAX
               END-IF
           END-PERFORM
           COMPUTE WS-AVG ROUNDED = WS-SUM / WS-N
           DIVIDE WS-SUM BY WS-N GIVING WS-AVGT
           DIVIDE WS-SUM BY WS-N GIVING WS-QUOT REMAINDER WS-REM.
       PRINT-RESULT.
           MOVE WS-N TO WS-CNT
           DISPLAY "COUNT: " WS-CNT
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > WS-N
               MOVE WS-ITEM(WS-I) TO WS-OUT
               DISPLAY "ITEM " WS-I ": " WS-OUT
           END-PERFORM
           MOVE WS-SUM TO WS-OUT
           DISPLAY "SUM: " WS-OUT
           MOVE WS-MAX TO WS-OUT
           DISPLAY "MAX: " WS-OUT
           MOVE WS-AVG TO WS-OUT
           DISPLAY "AVG ROUNDED: " WS-OUT
           MOVE WS-AVGT TO WS-OUT
           DISPLAY "AVG TRUNC: " WS-OUT
           DISPLAY "QUOT: " WS-QUOT " REM: " WS-REM.
