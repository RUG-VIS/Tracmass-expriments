SUBROUTINE setup_grid
    ! =============================================================
    ! Set up the grid
    ! =============================================================
    ! Subroutine for defining the grid of the GCM. Run once
    ! before the loop starts.
    ! -------------------------------------------------------------
    ! The following arrays have to be populated:
    ! 
    !  dxdy - Area of horizontal cell-walls.
    !  dzt  - Height of k-cells in 4 dim
    !  kmt  - Number of k-cells from surface to seafloor.
    ! 
    ! The following might be needed to calculate
    ! dxdy, uflux, and vflux
    ! 
    !  dzu - Height of each u-gridcell.
    !  dzv - Height of each v-gridcell.
    !  dxv -
    !  dyu -
    ! -------------------------------------------------------------

    USE mod_precdef
    USE mod_param

    USE mod_grid
  
    IMPLICIT NONE


    ! Allocate kmu and kmv
    ALLOCATE ( kmu(imt,jmt), kmv(imt,jmt) )
  
    ! Dx and Dy in [m]
    dxv(:,:) = 41.7851486206055_DP
    dyu(:,:) = 14.613778114_DP
  
    ! Vertical resolution
    dzt(:,:,:,:) = 1.
    ! kmt(:,:) = 1
  
    ! Total area
    dxdy(:,:) = dxv(:,:)*dyu(:,:)
  
    ! Mask
    mask(:,:) = 1
  
  END SUBROUTINE setup_grid
  
