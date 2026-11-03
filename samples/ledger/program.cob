       IDENTIFICATION DIVISION.
       PROGRAM-ID. LEDGER.
      * Applies a transaction file to a balance and writes a report.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT TRANS-FILE ASSIGN TO "TRANS.DAT"
               ORGANIZATION IS LINE SEQUENTIAL
               FILE STATUS IS WS-FS.
           SELECT REPORT-FILE ASSIGN TO "REPORT.TXT"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD TRANS-FILE.
           COPY TRANSREC.
       FD REPORT-FILE.
       01 REPORT-REC.
          05 R-ACCT     PIC X(6).
          05 R-SEP1     PIC X.
          05 R-TYPE     PIC X(8).
          05 R-SEP2     PIC X.
          05 R-AMT      PIC ZZ,ZZ9.99.
          05 R-SEP3     PIC X.
          05 R-BAL      PIC -ZZ,ZZ9.99.
       WORKING-STORAGE SECTION.
       01 WS-FS         PIC XX.
       01 WS-EOF        PIC X VALUE "N".
       01 WS-BAL        PIC S9(6)V99 VALUE 0.
       01 WS-NREAD      PIC 9(3) VALUE 0.
       01 WS-NERR       PIC 9(3) VALUE 0.
       01 WS-TOTAL-OUT  PIC -ZZZ,ZZ9.99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM OPEN-FILES
           PERFORM PROCESS-ALL UNTIL WS-EOF = "Y"
           PERFORM CLOSE-FILES
           PERFORM SUMMARY
           STOP RUN.
       OPEN-FILES.
           OPEN INPUT TRANS-FILE
           IF WS-FS NOT = "00"
               DISPLAY "FILE ERROR " WS-FS
               STOP RUN
           END-IF
           OPEN OUTPUT REPORT-FILE.
       PROCESS-ALL.
           READ TRANS-FILE
               AT END MOVE "Y" TO WS-EOF
               NOT AT END PERFORM APPLY-TRANS
           END-READ.
       APPLY-TRANS.
           ADD 1 TO WS-NREAD
           MOVE SPACES TO REPORT-REC
           MOVE T-ACCT TO R-ACCT
           EVALUATE T-TYPE
               WHEN "D"
                   ADD T-AMT TO WS-BAL
                   MOVE "DEPOSIT" TO R-TYPE
               WHEN "W"
                   SUBTRACT T-AMT FROM WS-BAL
                   MOVE "WITHDRAW" TO R-TYPE
               WHEN OTHER
                   ADD 1 TO WS-NERR
                   MOVE "REJECT" TO R-TYPE
           END-EVALUATE
           MOVE T-AMT TO R-AMT
           MOVE WS-BAL TO R-BAL
           WRITE REPORT-REC.
       CLOSE-FILES.
           CLOSE TRANS-FILE REPORT-FILE.
       SUMMARY.
           MOVE WS-BAL TO WS-TOTAL-OUT
           DISPLAY "RECORDS: " WS-NREAD " ERRORS: " WS-NERR
           DISPLAY "BALANCE: " WS-TOTAL-OUT.
