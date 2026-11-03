       IDENTIFICATION DIVISION.
       PROGRAM-ID. ROUTER.
      * Command loop written with GO TO, as in a lot of old code.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 WS-CMD        PIC X.
       01 WS-AMT        PIC 9(4)V99.
       01 WS-TOTAL      PIC S9(5)V99 VALUE 0.
       01 WS-COUNT      PIC 9(2) VALUE 0.
       01 WS-OUT        PIC -ZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           DISPLAY "READY".
       READ-LOOP.
           ACCEPT WS-CMD
           ADD 1 TO WS-COUNT
           IF WS-CMD = "E" GO TO FINISH.
           IF WS-CMD = "A" GO TO DO-ADD.
           IF WS-CMD = "S" GO TO DO-SUB.
           DISPLAY "BAD COMMAND " WS-CMD
           GO TO READ-LOOP.
       DO-ADD.
           ACCEPT WS-AMT
           ADD WS-AMT TO WS-TOTAL
               ON SIZE ERROR GO TO OVERFLOW-EXIT.
           GO TO SHOW-TOTAL.
       DO-SUB.
           ACCEPT WS-AMT
           SUBTRACT WS-AMT FROM WS-TOTAL
               ON SIZE ERROR GO TO OVERFLOW-EXIT.
       SHOW-TOTAL.
           MOVE WS-TOTAL TO WS-OUT
           DISPLAY "TOTAL " WS-OUT
           GO TO READ-LOOP.
       OVERFLOW-EXIT.
           DISPLAY "OVERFLOW"
           GO TO FINISH.
       FINISH.
           DISPLAY "COMMANDS: " WS-COUNT
           STOP RUN.
       DEAD-PARA.
           DISPLAY "NEVER".
