package body Sign_Checks is
   function Positive_Value (Value : Integer) return Integer is
   begin
      if Value > 0 then
         return Value;
      end if;
      return 0;
   end Positive_Value;

   function Negative_Value (Value : Integer) return Integer is
   begin
      if Value < 0 then
         return -Value;
      end if;
      return 0;
   end Negative_Value;

   function Both_Positive (X : Integer; Y : Integer) return Boolean is
   begin
      if X > 0 and then Y > 0 then
         return True;
      end if;
      return False;
   end Both_Positive;
end Sign_Checks;
