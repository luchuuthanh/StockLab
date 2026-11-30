"""CV03 owner rule: five sessions is a review window, not a forced confirmation."""
def wave_status(long_divergence_active, short_divergence_active, macd, elapsed=None):
    if long_divergence_active:
        if macd is not None and macd < 0:
            return "confirmed_wave_end"
        return "wave_end_warning_pending"
    if short_divergence_active:
        return "correction_warning"
    return "no_warning"

if __name__ == "__main__":
    for day in (0,2,5,6,20):
        assert wave_status(True,False,0.1,day)=="wave_end_warning_pending"
        assert wave_status(True,False,-0.1,day)=="confirmed_wave_end"
        assert wave_status(False,True,-0.1,day)=="correction_warning"
    assert wave_status(True,False,None,5)=="wave_end_warning_pending"
    print("warning state assertions passed")
