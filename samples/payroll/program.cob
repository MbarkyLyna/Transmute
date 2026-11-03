       IDENTIFICATION DIVISION.
       PROGRAM-ID. PAYROLL.
      * Weekly pay: overtime, grade bonus, fixed deduction, adjustment.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-GRADE      PIC X.
       01 WS-HOURS      PIC 9(3)V9.
       01 WS-RATE       PIC 9(3)V99.
       01 WS-BASE       PIC S9(7)V99.
       01 WS-OT         PIC S9(7)V99.
       01 WS-BONUS      PIC S9(5)V99.
       01 WS-NET        PIC S9(7)V99.
       01 WS-ADJ        PIC S9(7)V99.
       01 WS-OUT        PIC Z,ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM READ-INPUT
           PERFORM COMPUTE-PAY
           PERFORM PRINT-RESULT
           STOP RUN.
       READ-INPUT.
           ACCEPT WS-GRADE
           ACCEPT WS-HOURS
           ACCEPT WS-RATE.
       COMPUTE-PAY.
           IF WS-HOURS > 40
               COMPUTE WS-BASE = 40 * WS-RATE
               COMPUTE WS-OT ROUNDED = (WS-HOURS - 40) * WS-RATE * 1.5
           ELSE
               COMPUTE WS-BASE = WS-HOURS * WS-RATE
               MOVE 0 TO WS-OT
           END-IF
           EVALUATE WS-GRADE
               WHEN "A" MOVE 500.00 TO WS-BONUS
               WHEN "B" THRU "D" MOVE 150.25 TO WS-BONUS
               WHEN OTHER MOVE 0 TO WS-BONUS
           END-EVALUATE
           COMPUTE WS-NET = WS-BASE + WS-OT + WS-BONUS - 400.00
           COMPUTE WS-ADJ ROUNDED = WS-NET * 0.015.
       PRINT-RESULT.
           DISPLAY "NET: " WS-NET
           DISPLAY "ADJ: " WS-ADJ
           MOVE WS-NET TO WS-OUT
           DISPLAY "ABS: " WS-OUT
           IF WS-NET < 0
               DISPLAY "STATUS: NEGATIVE"
           ELSE
               DISPLAY "STATUS: OK"
           END-IF.
       AUDIT-PARA.
           DISPLAY "AUDIT NOT USED".
