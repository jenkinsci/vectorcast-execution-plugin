with Ada.Command_Line;
with VCAST_COVER_IO;
with Sign_Checks;
with Zero_Check;

procedure Ada_Executable is
   use Ada.Command_Line;
begin
   if Argument_Count /= 1 then
      Set_Exit_Status (Failure);
   elsif Argument (1) = "positive" then
      if Sign_Checks.Positive_Value (5) /= 5 then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "positive-zero" then
      if Sign_Checks.Positive_Value (0) /= 0 then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "negative" then
      if Sign_Checks.Negative_Value (-5) /= 5 then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "negative-zero" then
      if Sign_Checks.Negative_Value (0) /= 0 then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "zero" then
      if not Zero_Check.Is_Zero (0) then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "zero-nonzero" then
      if Zero_Check.Is_Zero (1) then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "both-positive" then
      if not Sign_Checks.Both_Positive (1, 1) then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "x-negative" then
      if Sign_Checks.Both_Positive (-1, 1) then Set_Exit_Status (Failure); end if;
   elsif Argument (1) = "y-negative" then
      if Sign_Checks.Both_Positive (1, -1) then Set_Exit_Status (Failure); end if;
   else
      Set_Exit_Status (Failure);
   end if;
   -- Ada system-test executables must explicitly write their probe data.
   VCAST_COVER_IO.VCAST_DUMP_COVERAGE_DATA;
end Ada_Executable;
